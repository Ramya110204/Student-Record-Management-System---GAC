from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Value
from django.db.models.functions import Concat
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import FACULTY_AND_ADMIN_ROLES, STAFF_ROLES, role_required
from apps.academics.models import AcademicYear
from apps.attendance.services import get_student_attendance_summary
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.departments.models import Department
from apps.examinations.models import Marks, Result
from apps.programmes.models import Programme
from apps.students.forms import EnrollmentForm, GuardianForm, StudentForm
from apps.students.models import Guardian, Student, StudentEnrollment
from apps.students.services import (
    can_user_access_student,
    enroll_student_in_semester,
    get_scoped_students_queryset,
    promote_student_semester,
)


SORT_FIELDS = {
    "register_number": "register_number",
    "name": "first_name",
    "department": "department__name",
    "programme": "programme__name",
    "level": "academic_level",
    "semester": "current_semester",
    "year": "academic_year__start_date",
    "status": "student_status",
}


def _build_query_without(query_dict, exclude_key: str) -> str:
    params = query_dict.copy()
    params.pop(exclude_key, None)
    params.pop("page", None)
    if exclude_key == "academic_level":
        params.pop("level", None)
    encoded = params.urlencode()
    return f"?{encoded}" if encoded else "?"


@role_required(*STAFF_ROLES)
def student_list(request):
    """List students with validated multi-criteria search, academic filters, sorting, and pagination."""
    qs = get_scoped_students_queryset(request.user)

    query = request.GET.get("q", "").strip()
    dept_id = request.GET.get("department", "").strip()
    prog_id = request.GET.get("programme", "").strip()
    level = (request.GET.get("academic_level") or request.GET.get("level") or "").strip().upper()
    year_id = request.GET.get("academic_year", "").strip()
    semester = request.GET.get("semester", "").strip()
    status = request.GET.get("status", "").strip().upper()

    sort_key = request.GET.get("sort", "register_number").strip()
    sort_dir = request.GET.get("dir", "asc").strip().lower()
    if sort_key not in SORT_FIELDS:
        sort_key = "register_number"
    if sort_dir not in ("asc", "desc"):
        sort_dir = "asc"

    active_filters = []

    if query:
        qs = qs.annotate(
            search_full_name=Concat("first_name", Value(" "), "last_name")
        ).filter(
            Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(search_full_name__icontains=query)
            | Q(register_number__icontains=query)
            | Q(student_id__icontains=query)
            | Q(email__icontains=query)
            | Q(mobile_number__icontains=query)
            | Q(department__name__icontains=query)
            | Q(department__short_name__icontains=query)
            | Q(programme__name__icontains=query)
        )
        active_filters.append(
            {
                "label": f"Search: {query}",
                "remove_url": _build_query_without(request.GET, "q"),
            }
        )

    if dept_id.isdigit():
        dept_obj = Department.objects.filter(pk=int(dept_id), is_deleted=False).first()
        if dept_obj:
            qs = qs.filter(department_id=dept_obj.pk)
            active_filters.append(
                {
                    "label": f"Department: {dept_obj.display_short_name}",
                    "remove_url": _build_query_without(request.GET, "department"),
                }
            )
        else:
            dept_id = ""
    else:
        dept_id = ""

    if prog_id.isdigit():
        prog_obj = Programme.objects.filter(pk=int(prog_id), is_deleted=False).first()
        if prog_obj:
            qs = qs.filter(programme_id=prog_obj.pk)
            active_filters.append(
                {
                    "label": f"Programme: {prog_obj.name}",
                    "remove_url": _build_query_without(request.GET, "programme"),
                }
            )
        else:
            prog_id = ""
    else:
        prog_id = ""

    valid_levels = dict(Programme.AcademicLevel.choices)
    if level in valid_levels:
        qs = qs.filter(academic_level=level)
        active_filters.append(
            {
                "label": f"Level: {valid_levels[level]}",
                "remove_url": _build_query_without(request.GET, "academic_level"),
            }
        )
    else:
        level = ""

    if year_id.isdigit():
        year_obj = AcademicYear.objects.filter(pk=int(year_id)).first()
        if year_obj:
            qs = qs.filter(academic_year_id=year_obj.pk)
            active_filters.append(
                {
                    "label": f"Academic Year: {year_obj.name}",
                    "remove_url": _build_query_without(request.GET, "academic_year"),
                }
            )
        else:
            year_id = ""
    else:
        year_id = ""

    if semester.isdigit() and 1 <= int(semester) <= 12:
        qs = qs.filter(current_semester=int(semester))
        active_filters.append(
            {
                "label": f"Semester: {semester}",
                "remove_url": _build_query_without(request.GET, "semester"),
            }
        )
    else:
        semester = ""

    valid_statuses = dict(Student.StudentStatus.choices)
    if status in valid_statuses:
        qs = qs.filter(student_status=status)
        active_filters.append(
            {
                "label": f"Status: {valid_statuses[status]}",
                "remove_url": _build_query_without(request.GET, "status"),
            }
        )
    else:
        status = ""

    order_expr = SORT_FIELDS[sort_key]
    if sort_dir == "desc":
        order_expr = f"-{order_expr}"
    qs = qs.order_by(order_expr, "register_number")

    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    departments_qs = Department.objects.filter(is_deleted=False).order_by("name")
    programmes_qs = Programme.objects.filter(is_deleted=False).order_by("name")
    if request.user.is_department_head and request.user.department_id:
        departments_qs = departments_qs.filter(pk=request.user.department_id)
        programmes_qs = programmes_qs.filter(department_id=request.user.department_id)

    base_params = request.GET.copy()
    base_params.pop("page", None)
    base_params.pop("sort", None)
    base_params.pop("dir", None)
    sort_query_prefix = f"{base_params.urlencode()}&" if base_params else ""

    return render(
        request,
        "students/student_list.html",
        {
            "page_obj": page_obj,
            "total_count": paginator.count,
            "active_filters": active_filters,
            "departments": departments_qs,
            "programmes": programmes_qs,
            "academic_years": AcademicYear.objects.all(),
            "level_choices": Programme.AcademicLevel.choices,
            "status_choices": Student.StudentStatus.choices,
            "sort": {
                "field": sort_key,
                "dir": sort_dir,
                "next_dir": "desc" if sort_dir == "asc" else "asc",
                "query_prefix": sort_query_prefix,
            },
            "filters": {
                "q": query,
                "department": dept_id,
                "programme": prog_id,
                "academic_level": level,
                "academic_year": year_id,
                "semester": semester,
                "status": status,
            },
        },
    )


@login_required
def my_profile(request):
    """Redirect authenticated Student user to their personal profile record."""
    if not request.user.is_student:
        return redirect("students:list")
    student = get_object_or_404(Student, user=request.user, is_deleted=False)
    return redirect("students:detail", pk=student.pk)


@login_required
def student_detail(request, pk: int):
    """Display complete student profile, guardian, enrolments, attendance, and published results."""
    student = get_object_or_404(
        Student.objects.select_related("department", "programme", "academic_year", "user"),
        pk=pk,
        is_deleted=False,
    )
    if not can_user_access_student(request.user, student):
        raise PermissionDenied("You are not authorized to view this student's record.")

    guardian = getattr(student, "guardian", None)
    enrollments = student.enrollments.select_related(
        "programme", "academic_year", "semester"
    ).prefetch_related("subject_enrollments__curriculum__subject")

    attendance_summary = get_student_attendance_summary(student)

    # Students must ONLY see published results; staff can see published or all depending on context
    results_qs = Result.objects.filter(student=student).select_related(
        "examination", "examination__academic_year"
    )
    marks_qs = Marks.objects.filter(student=student).select_related(
        "examination", "subject"
    )
    if request.user.is_student:
        results_qs = results_qs.filter(is_published=True, examination__is_published=True)
        marks_qs = marks_qs.filter(examination__is_published=True)

    return render(
        request,
        "students/student_detail.html",
        {
            "student": student,
            "guardian": guardian,
            "enrollments": enrollments,
            "attendance_summary": attendance_summary,
            "results": results_qs.order_by("-examination__semester_number", "-examination__exam_date"),
            "marks_list": marks_qs.order_by("-examination__semester_number", "subject__code"),
            "academic_years": AcademicYear.objects.filter(is_active=True),
        },
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def student_create(request):
    """Create a new student along with guardian details and initial semester enrolment."""
    student_form = StudentForm(request.POST or None, request.FILES or None)
    guardian_form = GuardianForm(request.POST or None, prefix="guardian")

    if request.method == "POST":
        if student_form.is_valid() and guardian_form.is_valid():
            with transaction.atomic():
                student = student_form.save()
                guardian = guardian_form.save(commit=False)
                guardian.student = student
                guardian.save()
                enroll_student_in_semester(
                    student=student,
                    academic_year=student.academic_year,
                    semester_number=student.current_semester,
                    actor=request.user,
                    request=request,
                )
                log_audit_event(
                    action=AuditLog.Action.CREATE,
                    model_name="Student",
                    object_id=str(student.pk),
                    object_repr=str(student),
                    request=request,
                )
            messages.success(
                request,
                f"Student '{student.full_name}' ({student.register_number}) added and enrolled.",
            )
            return redirect("students:detail", pk=student.pk)

    return render(
        request,
        "students/student_form.html",
        {
            "student_form": student_form,
            "guardian_form": guardian_form,
            "title": "Add New Student",
            "is_edit": False,
        },
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def student_edit(request, pk: int):
    """Edit student and guardian records."""
    student = get_object_or_404(
        Student.objects.select_related("department", "programme", "academic_year", "user"),
        pk=pk,
        is_deleted=False,
    )
    guardian_instance, _ = Guardian.objects.get_or_create(
        student=student,
        defaults={
            "guardian_name": "Pending Update",
            "relationship": Guardian.Relationship.FATHER,
            "mobile_number": student.mobile_number,
            "address": student.address,
        },
    )
    student_form = StudentForm(request.POST or None, request.FILES or None, instance=student)
    guardian_form = GuardianForm(request.POST or None, instance=guardian_instance, prefix="guardian")

    if request.method == "POST":
        prev_sem = student.current_semester
        prev_year_id = student.academic_year_id
        prev_prog_id = student.programme_id
        if student_form.is_valid() and guardian_form.is_valid():
            with transaction.atomic():
                student = student_form.save()
                guardian = guardian_form.save(commit=False)
                guardian.student = student
                guardian.save()
                has_current_enrollment = StudentEnrollment.objects.filter(
                    student=student,
                    programme=student.programme,
                    academic_year=student.academic_year,
                    semester_number=student.current_semester,
                ).exists()
                if (
                    not has_current_enrollment
                    or student.current_semester != prev_sem
                    or student.academic_year_id != prev_year_id
                    or student.programme_id != prev_prog_id
                    or student.student_status == Student.StudentStatus.GRADUATED
                ):
                    enroll_student_in_semester(
                        student=student,
                        academic_year=student.academic_year,
                        semester_number=student.current_semester,
                        actor=request.user,
                        request=request,
                    )
                log_audit_event(
                    action=AuditLog.Action.UPDATE,
                    model_name="Student",
                    object_id=str(student.pk),
                    object_repr=str(student),
                    request=request,
                )
            messages.success(request, f"Student '{student.full_name}' updated successfully.")
            return redirect("students:detail", pk=student.pk)

    return render(
        request,
        "students/student_form.html",
        {
            "student_form": student_form,
            "guardian_form": guardian_form,
            "title": f"Edit Student: {student.register_number}",
            "is_edit": True,
            "student": student,
        },
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
@require_POST
def student_delete(request, pk: int):
    """Soft-delete (archive) a student record while preserving academic history."""
    student = get_object_or_404(Student, pk=pk, is_deleted=False)
    student.is_deleted = True
    student.save(update_fields=["is_deleted", "updated_at"])
    if student.user_id:
        student.user.is_active = False
        student.user.save(update_fields=["is_active", "updated_at"])
    log_audit_event(
        action=AuditLog.Action.ARCHIVE,
        model_name="Student",
        object_id=str(student.pk),
        object_repr=str(student),
        request=request,
    )
    messages.success(request, f"Student '{student.full_name}' removed.")
    return redirect("students:list")


@role_required(*STAFF_ROLES)
def enrollment_list(request):
    """View and manage semester enrolments."""
    qs = StudentEnrollment.objects.select_related(
        "student",
        "student__department",
        "programme",
        "academic_year",
        "semester",
    ).filter(student__is_deleted=False)

    if request.user.is_department_head and request.user.department_id:
        qs = qs.filter(student__department_id=request.user.department_id)

    year_id = request.GET.get("academic_year", "").strip()
    prog_id = request.GET.get("programme", "").strip()
    query = request.GET.get("q", "").strip()

    if year_id.isdigit():
        qs = qs.filter(academic_year_id=int(year_id))
    else:
        year_id = ""
    if prog_id.isdigit():
        qs = qs.filter(programme_id=int(prog_id))
    else:
        prog_id = ""
    if query:
        qs = qs.filter(
            Q(student__register_number__icontains=query)
            | Q(student__first_name__icontains=query)
            | Q(student__last_name__icontains=query)
        )

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "students/enrollment_list.html",
        {
            "page_obj": page_obj,
            "academic_years": AcademicYear.objects.all(),
            "programmes": Programme.objects.filter(is_deleted=False).order_by("name"),
            "filters": {"academic_year": year_id, "programme": prog_id, "q": query},
        },
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def enrollment_create(request):
    """Enroll a student into a semester and automatically link curriculum subjects."""
    form = EnrollmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        enrollment = enroll_student_in_semester(
            student=form.cleaned_data["student"],
            academic_year=form.cleaned_data["academic_year"],
            semester_number=form.cleaned_data["semester_number"],
            semester=form.cleaned_data.get("semester"),
            actor=request.user,
            request=request,
        )
        messages.success(request, f"Enrolled {enrollment.student.register_number} in Semester {enrollment.semester_number}.")
        return redirect("students:enrollment_list")
    return render(
        request,
        "students/enrollment_form.html",
        {"form": form, "title": "Enroll Student in Semester"},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
@require_POST
def student_promote(request, pk: int):
    """Promote a student to the next semester or mark them Graduated."""
    student = get_object_or_404(Student, pk=pk, is_deleted=False)
    year_id = request.POST.get("target_academic_year")
    target_year = (
        get_object_or_404(AcademicYear, pk=year_id)
        if year_id
        else student.academic_year
    )
    outcome = promote_student_semester(
        student=student,
        target_academic_year=target_year,
        actor=request.user,
        request=request,
    )
    if outcome["graduated"]:
        messages.success(request, f"{student.full_name} has completed all semesters and is now Graduated.")
    else:
        messages.success(request, f"{student.full_name} promoted to Semester {outcome['new_semester']}.")
    return redirect("students:detail", pk=student.pk)
