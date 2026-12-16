from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import STAFF_ROLES, role_required
from apps.academics.models import AcademicYear
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.curriculum.forms import CurriculumForm, SubjectForm
from apps.curriculum.models import Curriculum, Subject, SubjectType
from apps.departments.models import Department
from apps.programmes.models import Programme


@role_required(*STAFF_ROLES)
def subject_list(request):
    """List and filter subjects in the academic catalogue."""
    qs = Subject.objects.select_related("primary_department").all()

    query = request.GET.get("q", "").strip()
    dept_id = request.GET.get("department", "").strip()
    level = request.GET.get("level", "").strip()
    subject_type = request.GET.get("subject_type", "").strip()
    status = request.GET.get("status", "").strip()

    if status == "archived":
        qs = qs.filter(is_deleted=True)
    elif status == "active":
        qs = qs.filter(is_deleted=False, is_active=True)
    elif status == "inactive":
        qs = qs.filter(is_deleted=False, is_active=False)

    if query:
        qs = qs.filter(Q(code__icontains=query) | Q(name__icontains=query))
    if dept_id.isdigit():
        qs = qs.filter(primary_department_id=int(dept_id))
    else:
        dept_id = ""
    if level:
        qs = qs.filter(academic_level=level)
    if subject_type:
        qs = qs.filter(subject_type=subject_type)

    paginator = Paginator(qs.order_by("is_deleted", "code"), 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "curriculum/subject_list.html",
        {
            "page_obj": page_obj,
            "departments": Department.objects.filter(is_deleted=False).order_by("name"),
            "level_choices": Subject.LevelChoices.choices,
            "type_choices": SubjectType.choices,
            "filters": {
                "q": query,
                "department": dept_id,
                "level": level,
                "subject_type": subject_type,
                "status": status,
            },
        },
    )


@role_required(*STAFF_ROLES)
def subject_detail(request, pk: int):
    """Show subject metadata and all programme curriculum allocations."""
    subject = get_object_or_404(
        Subject.objects.select_related("primary_department"), pk=pk, is_deleted=False
    )
    allocations = (
        subject.curriculum_allocations.select_related("programme__department", "academic_year")
        .order_by("programme__name", "semester_number")
    )
    return render(
        request,
        "curriculum/subject_detail.html",
        {"subject": subject, "allocations": allocations},
    )


@role_required(*STAFF_ROLES)
def subject_create(request):
    """Create a new subject."""
    form = SubjectForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        subject = form.save()
        log_audit_event(
            action=AuditLog.Action.CREATE,
            model_name="Subject",
            object_id=str(subject.pk),
            object_repr=str(subject),
            request=request,
        )
        messages.success(request, f"Subject '{subject}' created.")
        return redirect("curriculum:subject_list")
    return render(
        request,
        "curriculum/subject_form.html",
        {"form": form, "title": "Add Subject"},
    )


@role_required(*STAFF_ROLES)
def subject_edit(request, pk: int):
    """Edit an existing subject."""
    subject = get_object_or_404(Subject, pk=pk, is_deleted=False)
    if (
        request.user.is_department_head
        and request.user.department_id
        and subject.primary_department_id != request.user.department_id
    ):
        raise PermissionDenied("Department Heads can only edit subjects in their own department.")

    form = SubjectForm(request.POST or None, instance=subject, user=request.user)
    if request.method == "POST" and form.is_valid():
        subject = form.save()
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            model_name="Subject",
            object_id=str(subject.pk),
            object_repr=str(subject),
            request=request,
        )
        messages.success(request, f"Subject '{subject}' updated.")
        return redirect("curriculum:subject_list")
    return render(
        request,
        "curriculum/subject_form.html",
        {"form": form, "title": f"Edit {subject.code}"},
    )


@role_required(*STAFF_ROLES)
@require_POST
def subject_delete(request, pk: int):
    """Soft-delete a subject."""
    subject = get_object_or_404(Subject, pk=pk, is_deleted=False)
    if (
        request.user.is_department_head
        and request.user.department_id
        and subject.primary_department_id != request.user.department_id
    ):
        raise PermissionDenied("Department Heads can only archive subjects in their own department.")
    subject.is_deleted = True
    subject.is_active = False
    subject.save(update_fields=["is_deleted", "is_active", "updated_at"])
    log_audit_event(
        action=AuditLog.Action.ARCHIVE,
        model_name="Subject",
        object_id=str(subject.pk),
        object_repr=str(subject),
        request=request,
    )
    messages.success(request, f"Subject '{subject}' archived.")
    return redirect("curriculum:subject_list")


@role_required(*STAFF_ROLES)
@require_POST
def subject_restore(request, pk: int):
    """Restore (unarchive) a soft-deleted subject."""
    subject = get_object_or_404(Subject, pk=pk, is_deleted=True)
    if (
        request.user.is_department_head
        and request.user.department_id
        and subject.primary_department_id != request.user.department_id
    ):
        raise PermissionDenied("Department Heads can only restore subjects in their own department.")
    subject.is_deleted = False
    subject.is_active = True
    subject.save(update_fields=["is_deleted", "is_active", "updated_at"])
    log_audit_event(
        action=AuditLog.Action.UPDATE,
        model_name="Subject",
        object_id=str(subject.pk),
        object_repr=f"Restored: {subject}",
        request=request,
    )
    messages.success(request, f"Subject '{subject}' restored to active catalogue.")
    return redirect("curriculum:subject_list")


@role_required(*STAFF_ROLES)
def curriculum_list(request):
    """List programme-wise curriculum allocations with rich filters."""
    qs = Curriculum.objects.select_related(
        "programme",
        "programme__department",
        "subject",
        "academic_year",
        "semester",
    ).all()

    if request.user.is_department_head and request.user.department_id:
        qs = qs.filter(programme__department_id=request.user.department_id)

    programme_id = request.GET.get("programme", "").strip()
    dept_id = request.GET.get("department", "").strip()
    year_id = request.GET.get("academic_year", "").strip()
    semester_num = request.GET.get("semester", "").strip()
    query = request.GET.get("q", "").strip()

    if programme_id.isdigit():
        qs = qs.filter(programme_id=int(programme_id))
    else:
        programme_id = ""
    if dept_id.isdigit():
        qs = qs.filter(programme__department_id=int(dept_id))
    else:
        dept_id = ""
    if year_id.isdigit():
        qs = qs.filter(academic_year_id=int(year_id))
    else:
        year_id = ""
    if semester_num.isdigit():
        qs = qs.filter(semester_number=int(semester_num))
    else:
        semester_num = ""
    if query:
        qs = qs.filter(
            Q(subject__name__icontains=query)
            | Q(subject__code__icontains=query)
            | Q(programme__name__icontains=query)
        )

    paginator = Paginator(qs.order_by("programme__name", "semester_number", "subject__code"), 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "curriculum/curriculum_list.html",
        {
            "page_obj": page_obj,
            "programmes": Programme.objects.filter(is_deleted=False).order_by("name"),
            "departments": Department.objects.filter(is_deleted=False).order_by("name"),
            "academic_years": AcademicYear.objects.all(),
            "filters": {
                "programme": programme_id,
                "department": dept_id,
                "academic_year": year_id,
                "semester": semester_num,
                "q": query,
            },
        },
    )


@role_required(*STAFF_ROLES)
def curriculum_create(request):
    """Allocate a subject to a programme and semester."""
    form = CurriculumForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        log_audit_event(
            action=AuditLog.Action.CREATE,
            model_name="Curriculum",
            object_id=str(item.pk),
            object_repr=str(item),
            request=request,
        )
        messages.success(request, "Curriculum allocation added.")
        return redirect("curriculum:curriculum_list")
    return render(
        request,
        "curriculum/curriculum_form.html",
        {"form": form, "title": "Allocate Subject to Curriculum"},
    )


@role_required(*STAFF_ROLES)
def curriculum_edit(request, pk: int):
    """Modify a curriculum allocation."""
    item = get_object_or_404(Curriculum.objects.select_related("programme"), pk=pk)
    if (
        request.user.is_department_head
        and request.user.department_id
        and item.programme.department_id != request.user.department_id
    ):
        raise PermissionDenied("Cannot edit curriculum outside your department.")
    form = CurriculumForm(request.POST or None, instance=item, user=request.user)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            model_name="Curriculum",
            object_id=str(item.pk),
            object_repr=str(item),
            request=request,
        )
        messages.success(request, "Curriculum allocation updated.")
        return redirect("curriculum:curriculum_list")
    return render(
        request,
        "curriculum/curriculum_form.html",
        {"form": form, "title": f"Edit Curriculum: {item.subject.code}"},
    )


@role_required(*STAFF_ROLES)
@require_POST
def curriculum_delete(request, pk: int):
    """Remove a curriculum allocation."""
    item = get_object_or_404(Curriculum.objects.select_related("programme"), pk=pk)
    if (
        request.user.is_department_head
        and request.user.department_id
        and item.programme.department_id != request.user.department_id
    ):
        raise PermissionDenied("Cannot delete curriculum outside your department.")
    repr_str = str(item)
    item_id = str(item.pk)
    item.delete()
    log_audit_event(
        action=AuditLog.Action.DELETE,
        model_name="Curriculum",
        object_id=item_id,
        object_repr=repr_str,
        request=request,
    )
    messages.success(request, "Curriculum allocation removed.")
    return redirect("curriculum:curriculum_list")
