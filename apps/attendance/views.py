from datetime import date as dt_date
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.permissions import STAFF_ROLES, role_required
from apps.attendance.forms import AttendanceCorrectionForm, AttendanceSessionForm
from apps.attendance.models import Attendance
from apps.attendance.services import (
    calculate_attendance_percentage,
    get_attendance_status_badge,
    get_authorized_curricula_for_user,
    get_student_attendance_summary,
)
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.curriculum.models import Subject
from apps.students.models import Student


@login_required
def attendance_list(request):
    """View attendance history (scoped by role) and monthly/subject summaries."""
    if request.user.is_student:
        student = get_object_or_404(Student, user=request.user, is_deleted=False)
        summary = get_student_attendance_summary(student)
        records = Attendance.objects.filter(student=student).select_related(
            "subject", "academic_year"
        )
        paginator = Paginator(records, 25)
        page_obj = paginator.get_page(request.GET.get("page"))
        return render(
            request,
            "attendance/student_attendance.html",
            {"student": student, "summary": summary, "page_obj": page_obj},
        )

    qs = Attendance.objects.select_related(
        "student", "student__department", "student__programme", "subject", "academic_year", "marked_by"
    ).filter(student__is_deleted=False)

    if request.user.is_department_head and request.user.department_id:
        qs = qs.filter(student__department_id=request.user.department_id)
    elif request.user.is_faculty:
        auth_curricula = get_authorized_curricula_for_user(request.user)
        qs = qs.filter(
            Q(curriculum__in=auth_curricula) | Q(subject__in=auth_curricula.values("subject"))
        )

    query = request.GET.get("q", "").strip()
    subject_id = request.GET.get("subject", "").strip()
    status = request.GET.get("status", "").strip()
    month = request.GET.get("month", "").strip()  # YYYY-MM

    if query:
        qs = qs.filter(
            Q(student__register_number__icontains=query)
            | Q(student__first_name__icontains=query)
            | Q(student__last_name__icontains=query)
        )
    if subject_id.isdigit():
        qs = qs.filter(subject_id=int(subject_id))
    else:
        subject_id = ""
    if status:
        qs = qs.filter(status=status)
    if month and len(month) == 7 and "-" in month:
        y_str, m_str = month.split("-", 1)
        if y_str.isdigit() and m_str.isdigit():
            m_int = int(m_str)
            if 1 <= m_int <= 12:
                qs = qs.filter(date__year=int(y_str), date__month=m_int)
            else:
                month = ""
        else:
            month = ""

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    agg = qs.aggregate(
        total=Count("id"),
        present=Count("id", filter=Q(status=Attendance.Status.PRESENT)),
    )
    overall_pct = calculate_attendance_percentage(agg["present"] or 0, agg["total"] or 0)

    return render(
        request,
        "attendance/attendance_list.html",
        {
            "page_obj": page_obj,
            "subjects": Subject.objects.filter(is_deleted=False).order_by("code"),
            "status_choices": Attendance.Status.choices,
            "overall_pct": overall_pct,
            "overall_indicator": get_attendance_status_badge(overall_pct),
            "filters": {"q": query, "subject": subject_id, "status": status, "month": month},
        },
    )


@role_required(*STAFF_ROLES)
def mark_attendance(request):
    """Mark daily attendance for a curriculum subject without duplicate entries."""
    session_form = AttendanceSessionForm(request.GET or None, user=request.user)
    selected_curriculum = None
    selected_date = None
    roster = []

    curriculum_id = request.POST.get("curriculum_id") or request.GET.get("curriculum")
    date_str = request.POST.get("date") or request.GET.get("date")

    if curriculum_id and str(curriculum_id).isdigit() and date_str:
        auth_curricula = get_authorized_curricula_for_user(request.user)
        selected_curriculum = get_object_or_404(auth_curricula, pk=int(curriculum_id))
        try:
            selected_date = dt_date.fromisoformat(date_str)
        except ValueError:
            messages.error(request, "Invalid attendance date format. Please pick a valid date.")
            selected_curriculum = None
            selected_date = None

    if selected_curriculum and selected_date:
        enrolled_students = list(
            Student.objects.filter(
                is_deleted=False,
                student_status=Student.StudentStatus.ACTIVE,
                programme=selected_curriculum.programme,
                current_semester=selected_curriculum.semester_number,
            ).order_by("register_number")
        )

        existing_map = {
            rec.student_id: rec
            for rec in Attendance.objects.filter(
                subject=selected_curriculum.subject,
                date=selected_date,
                student__in=enrolled_students,
            )
        }

        if request.method == "POST":
            saved_count = 0
            to_update = []
            to_create = []
            now = timezone.now()
            valid_statuses = dict(Attendance.Status.choices)
            try:
                with transaction.atomic():
                    for student in enrolled_students:
                        status_val = request.POST.get(f"status_{student.pk}")
                        remarks_val = request.POST.get(f"remarks_{student.pk}", "").strip()
                        if status_val not in valid_statuses:
                            continue
                        if student.pk in existing_map:
                            rec = existing_map[student.pk]
                            rec.status = status_val
                            rec.remarks = remarks_val
                            rec.marked_by = request.user
                            rec.updated_at = now
                            to_update.append(rec)
                        else:
                            to_create.append(
                                Attendance(
                                    student=student,
                                    subject=selected_curriculum.subject,
                                    curriculum=selected_curriculum,
                                    academic_year=selected_curriculum.academic_year,
                                    semester_number=selected_curriculum.semester_number,
                                    date=selected_date,
                                    status=status_val,
                                    marked_by=request.user,
                                    remarks=remarks_val,
                                )
                            )
                        saved_count += 1
                    if to_update:
                        Attendance.objects.bulk_update(
                            to_update, ["status", "remarks", "marked_by", "updated_at"]
                        )
                    if to_create:
                        Attendance.objects.bulk_create(to_create)
                log_audit_event(
                    action=AuditLog.Action.CREATE,
                    model_name="Attendance",
                    object_id=str(selected_curriculum.pk),
                    object_repr=f"{selected_curriculum.subject.code} on {selected_date} ({saved_count} records)",
                    request=request,
                )
                messages.success(
                    request,
                    f"Attendance saved for {saved_count} student(s) on {selected_date}.",
                )
                return redirect("attendance:list")
            except IntegrityError:
                messages.error(request, "Duplicate attendance detected for the same student, subject, and date.")

        for student in enrolled_students:
            existing = existing_map.get(student.pk)
            roster.append(
                {
                    "student": student,
                    "status": existing.status if existing else Attendance.Status.PRESENT,
                    "remarks": existing.remarks if existing else "",
                    "already_marked": existing is not None,
                }
            )

    return render(
        request,
        "attendance/mark_attendance.html",
        {
            "session_form": session_form,
            "selected_curriculum": selected_curriculum,
            "selected_date": selected_date,
            "roster": roster,
            "status_choices": Attendance.Status.choices,
        },
    )


@role_required(*STAFF_ROLES)
def attendance_edit(request, pk: int):
    """Correct an existing attendance entry (authorized staff only)."""
    record = get_object_or_404(
        Attendance.objects.select_related("student", "subject", "curriculum"), pk=pk
    )
    if request.user.is_department_head and request.user.department_id:
        if record.student.department_id != request.user.department_id:
            raise PermissionDenied("Cannot edit attendance outside your department.")
    elif request.user.is_faculty:
        auth_curricula = get_authorized_curricula_for_user(request.user)
        if not auth_curricula.filter(subject=record.subject).exists():
            raise PermissionDenied("You are not authorized to correct attendance for this subject.")

    form = AttendanceCorrectionForm(request.POST or None, instance=record)
    if request.method == "POST" and form.is_valid():
        updated = form.save(commit=False)
        updated.marked_by = request.user
        updated.save()
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            model_name="Attendance",
            object_id=str(updated.pk),
            object_repr=str(updated),
            request=request,
        )
        messages.success(request, "Attendance record updated.")
        return redirect("attendance:list")

    return render(
        request,
        "attendance/attendance_edit.html",
        {"form": form, "record": record},
    )
