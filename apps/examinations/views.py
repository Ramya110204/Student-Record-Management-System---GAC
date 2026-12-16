from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import FACULTY_AND_ADMIN_ROLES, STAFF_ROLES, role_required
from apps.academics.models import AcademicYear
from apps.attendance.services import get_authorized_curricula_for_user
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.examinations.forms import ExaminationForm, GradingRuleForm
from apps.examinations.models import Examination, GradingRule, Marks, Result
from apps.examinations.services import (
    compute_marks_grade_and_status,
    ensure_default_grading_rules,
    get_cached_grading_rules,
    publish_examination_results,
    recompute_student_exam_result,
)
from apps.programmes.models import Programme
from apps.students.models import Student


@role_required(*STAFF_ROLES)
def examination_list(request):
    """List examinations with programme, exam type, and year filters."""
    qs = Examination.objects.select_related("programme", "programme__department", "academic_year")

    if request.user.is_department_head and request.user.department_id:
        qs = qs.filter(programme__department_id=request.user.department_id)

    prog_id = request.GET.get("programme", "").strip()
    exam_type = request.GET.get("exam_type", "").strip()
    year_id = request.GET.get("academic_year", "").strip()

    if prog_id.isdigit():
        qs = qs.filter(programme_id=int(prog_id))
    else:
        prog_id = ""
    if exam_type:
        qs = qs.filter(exam_type=exam_type)
    if year_id.isdigit():
        qs = qs.filter(academic_year_id=int(year_id))
    else:
        year_id = ""

    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "examinations/examination_list.html",
        {
            "page_obj": page_obj,
            "programmes": Programme.objects.filter(is_deleted=False).order_by("name"),
            "academic_years": AcademicYear.objects.all(),
            "exam_types": Examination.ExamType.choices,
            "filters": {"programme": prog_id, "exam_type": exam_type, "academic_year": year_id},
        },
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def examination_create(request):
    """Create a new examination."""
    form = ExaminationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        exam = form.save()
        log_audit_event(
            action=AuditLog.Action.CREATE,
            model_name="Examination",
            object_id=str(exam.pk),
            object_repr=str(exam),
            request=request,
        )
        messages.success(request, f"Examination '{exam.name}' created.")
        return redirect("examinations:list")
    return render(
        request,
        "examinations/examination_form.html",
        {"form": form, "title": "Create Examination"},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def examination_edit(request, pk: int):
    """Update examination metadata."""
    exam = get_object_or_404(Examination, pk=pk)
    form = ExaminationForm(request.POST or None, instance=exam)
    if request.method == "POST" and form.is_valid():
        exam = form.save()
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            model_name="Examination",
            object_id=str(exam.pk),
            object_repr=str(exam),
            request=request,
        )
        messages.success(request, f"Examination '{exam.name}' updated.")
        return redirect("examinations:list")
    return render(
        request,
        "examinations/examination_form.html",
        {"form": form, "title": f"Edit Examination: {exam.name}"},
    )


@role_required(*STAFF_ROLES)
def enter_marks(request, exam_pk: int):
    """Enter or update subject-wise marks for students in an examination."""
    exam = get_object_or_404(
        Examination.objects.select_related("programme", "academic_year"), pk=exam_pk
    )
    auth_curricula = get_authorized_curricula_for_user(request.user).filter(
        programme=exam.programme,
        academic_year=exam.academic_year,
        semester_number=exam.semester_number,
    )

    if not auth_curricula.exists():
        # Fallback if curriculum wasn't scoped to that exact academic year yet: allow matching programme+semester
        auth_curricula = get_authorized_curricula_for_user(request.user).filter(
            programme=exam.programme,
            semester_number=exam.semester_number,
        )

    curriculum_id = request.POST.get("curriculum_id") or request.GET.get("curriculum")
    selected_curriculum = None
    roster = []
    default_max_marks = Decimal("100")

    if curriculum_id and str(curriculum_id).isdigit():
        selected_curriculum = get_object_or_404(auth_curricula, pk=int(curriculum_id))
        students = list(
            Student.objects.filter(
                is_deleted=False,
                programme=exam.programme,
                current_semester=exam.semester_number,
            ).order_by("register_number")
        )

        existing_marks = {
            m.student_id: m
            for m in Marks.objects.filter(
                examination=exam,
                subject=selected_curriculum.subject,
                student__in=students,
            )
        }
        if existing_marks:
            first_mark = next(iter(existing_marks.values()))
            default_max_marks = first_mark.max_marks

        if request.method == "POST":
            try:
                max_marks_val = Decimal(request.POST.get("max_marks", "100"))
                if max_marks_val <= 0:
                    raise ValidationError("Maximum marks must be positive.")
            except (InvalidOperation, ValidationError):
                messages.error(request, "Invalid maximum marks value.")
                return redirect(f"{request.path}?curriculum={selected_curriculum.pk}")

            rules = get_cached_grading_rules()
            errors = []
            saved = 0
            with transaction.atomic():
                for student in students:
                    raw_obtained = request.POST.get(f"marks_{student.pk}", "").strip()
                    is_absent = request.POST.get(f"absent_{student.pk}") == "on"
                    remarks = request.POST.get(f"remarks_{student.pk}", "").strip()
                    if raw_obtained == "" and not is_absent:
                        continue
                    try:
                        obtained = Decimal("0.00") if is_absent else Decimal(raw_obtained)
                    except InvalidOperation:
                        errors.append(f"Invalid marks for {student.register_number}.")
                        continue

                    if obtained < 0 or obtained > max_marks_val:
                        errors.append(
                            f"{student.register_number}: marks ({obtained}) must be between 0 and {max_marks_val}."
                        )
                        continue

                    marks_obj = existing_marks.get(student.pk) or Marks(
                        examination=exam,
                        student=student,
                        subject=selected_curriculum.subject,
                        curriculum=selected_curriculum,
                    )
                    marks_obj.max_marks = max_marks_val
                    marks_obj.marks_obtained = obtained
                    marks_obj.result_status = (
                        Marks.ResultStatus.ABSENT if is_absent else Marks.ResultStatus.PASS
                    )
                    marks_obj.entered_by = request.user
                    marks_obj.remarks = remarks
                    marks_obj.full_clean()
                    grade, res_status = compute_marks_grade_and_status(marks_obj, rules=rules)
                    marks_obj.grade = grade
                    marks_obj.result_status = res_status
                    marks_obj.save()
                    recompute_student_exam_result(exam, student, rules=rules)
                    saved += 1

            if errors:
                for err in errors:
                    messages.error(request, err)
            if saved:
                log_audit_event(
                    action=AuditLog.Action.UPDATE,
                    model_name="Marks",
                    object_id=str(exam.pk),
                    object_repr=f"{exam.name} | {selected_curriculum.subject.code} ({saved} entries)",
                    request=request,
                )
                messages.success(request, f"Saved marks for {saved} student(s).")
                return redirect(f"{request.path}?curriculum={selected_curriculum.pk}")

        for student in students:
            m = existing_marks.get(student.pk)
            roster.append({"student": student, "marks": m})

    return render(
        request,
        "examinations/enter_marks.html",
        {
            "exam": exam,
            "curricula": auth_curricula,
            "selected_curriculum": selected_curriculum,
            "roster": roster,
            "default_max_marks": default_max_marks,
        },
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
@require_POST
def publish_results(request, exam_pk: int):
    """Publish examination results so students can view them."""
    exam = get_object_or_404(Examination, pk=exam_pk)
    count = publish_examination_results(exam, actor=request.user, request=request)
    messages.success(request, f"Published results for '{exam.name}' ({count} student record(s)).")
    return redirect("examinations:result_list")


@login_required
def result_list(request):
    """Display semester/examination results (students see only published own results)."""
    if request.user.is_student:
        student = get_object_or_404(Student, user=request.user, is_deleted=False)
        results = (
            Result.objects.filter(
                student=student,
                is_published=True,
                examination__is_published=True,
            )
            .select_related("examination", "examination__academic_year", "examination__programme")
            .order_by("-examination__semester_number")
        )
        marks = (
            Marks.objects.filter(
                student=student,
                examination__is_published=True,
            )
            .select_related("examination", "subject")
            .order_by("-examination__semester_number", "subject__code")
        )
        return render(
            request,
            "examinations/student_results.html",
            {"student": student, "results": results, "marks_list": marks},
        )

    qs = Result.objects.select_related(
        "student",
        "student__department",
        "examination",
        "examination__programme",
        "examination__academic_year",
    ).filter(student__is_deleted=False)

    if request.user.is_department_head and request.user.department_id:
        qs = qs.filter(student__department_id=request.user.department_id)

    exam_id = request.GET.get("examination", "").strip()
    status = request.GET.get("status", "").strip()
    query = request.GET.get("q", "").strip()

    if exam_id.isdigit():
        qs = qs.filter(examination_id=int(exam_id))
    else:
        exam_id = ""
    if status:
        qs = qs.filter(result_status=status)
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
        "examinations/result_list.html",
        {
            "page_obj": page_obj,
            "examinations": Examination.objects.all(),
            "status_choices": Result.ResultStatus.choices,
            "filters": {"examination": exam_id, "status": status, "q": query},
        },
    )


@login_required
def result_detail(request, pk: int):
    """Display detailed subject-wise marks card for a student result."""
    result_obj = get_object_or_404(
        Result.objects.select_related(
            "student",
            "student__department",
            "student__programme",
            "examination",
            "examination__academic_year",
        ),
        pk=pk,
    )
    if request.user.is_student:
        if result_obj.student.user_id != request.user.id or not (
            result_obj.is_published and result_obj.examination.is_published
        ):
            raise PermissionDenied("This result is not available for viewing.")
    elif request.user.is_department_head and request.user.department_id:
        if result_obj.student.department_id != request.user.department_id:
            raise PermissionDenied("Cannot view results outside your department.")

    marks = Marks.objects.filter(
        examination=result_obj.examination,
        student=result_obj.student,
    ).select_related("subject")

    return render(
        request,
        "examinations/result_detail.html",
        {"result": result_obj, "marks_list": marks},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def grading_rule_list(request):
    """View and add configurable grading rules."""
    ensure_default_grading_rules()
    rules = GradingRule.objects.all()
    form = GradingRuleForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        rule = form.save()
        log_audit_event(
            action=AuditLog.Action.CREATE,
            model_name="GradingRule",
            object_id=str(rule.pk),
            object_repr=str(rule),
            request=request,
        )
        messages.success(request, f"Grading rule '{rule.grade}' added.")
        return redirect("examinations:grading_rules")
    return render(
        request,
        "examinations/grading_rules.html",
        {"rules": rules, "form": form},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
@require_POST
def grading_rule_delete(request, pk: int):
    """Delete a grading rule."""
    rule = get_object_or_404(GradingRule, pk=pk)
    rule.delete()
    messages.success(request, "Grading rule deleted.")
    return redirect("examinations:grading_rules")
