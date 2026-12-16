from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import FACULTY_AND_ADMIN_ROLES, STAFF_ROLES, role_required
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.departments.models import Department
from apps.programmes.forms import ProgrammeForm
from apps.programmes.models import Programme


@role_required(*STAFF_ROLES)
def programme_list(request):
    """List UG and PG programmes with department, academic level, and status filters."""
    qs = Programme.objects.select_related("department").annotate(
        student_count=Count(
            "students",
            filter=Q(students__is_deleted=False),
            distinct=True,
        ),
    )

    if request.user.is_department_head and request.user.department_id:
        qs = qs.filter(department_id=request.user.department_id)

    query = request.GET.get("q", "").strip()
    dept_id = request.GET.get("department", "").strip()
    level = request.GET.get("level", "").strip()
    status = request.GET.get("status", "").strip()

    if status == "archived":
        qs = qs.filter(is_deleted=True)
    elif status == "active":
        qs = qs.filter(is_deleted=False, is_active=True)
    elif status == "inactive":
        qs = qs.filter(is_deleted=False, is_active=False)

    if query:
        qs = qs.filter(Q(name__icontains=query) | Q(code__icontains=query))
    if dept_id.isdigit():
        qs = qs.filter(department_id=int(dept_id))
    else:
        dept_id = ""
    if level:
        qs = qs.filter(academic_level=level)

    paginator = Paginator(qs.order_by("is_deleted", "academic_level", "name"), 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "programmes/programme_list.html",
        {
            "page_obj": page_obj,
            "departments": Department.objects.filter(is_deleted=False).order_by("name"),
            "level_choices": Programme.AcademicLevel.choices,
            "filters": {"q": query, "department": dept_id, "level": level, "status": status},
        },
    )


@role_required(*STAFF_ROLES)
def programme_detail(request, pk: int):
    """Display programme details along with semester-wise curriculum allocation."""
    programme = get_object_or_404(
        Programme.objects.select_related("department"), pk=pk, is_deleted=False
    )
    curriculum_items = (
        programme.curriculum_items.select_related("subject", "academic_year")
        .filter(is_active=True)
        .order_by("academic_year__name", "semester_number", "subject__code")
    )
    return render(
        request,
        "programmes/programme_detail.html",
        {"programme": programme, "curriculum_items": curriculum_items},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def programme_create(request):
    """Create a new UG or PG programme."""
    form = ProgrammeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        programme = form.save()
        log_audit_event(
            action=AuditLog.Action.CREATE,
            model_name="Programme",
            object_id=str(programme.pk),
            object_repr=str(programme),
            request=request,
        )
        messages.success(request, f"Programme '{programme.name}' created successfully.")
        return redirect("programmes:list")
    return render(
        request,
        "programmes/programme_form.html",
        {"form": form, "title": "Add Programme", "is_edit": False},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def programme_edit(request, pk: int):
    """Update an existing programme."""
    programme = get_object_or_404(Programme, pk=pk, is_deleted=False)
    form = ProgrammeForm(request.POST or None, instance=programme)
    if request.method == "POST" and form.is_valid():
        programme = form.save()
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            model_name="Programme",
            object_id=str(programme.pk),
            object_repr=str(programme),
            request=request,
        )
        messages.success(request, f"Programme '{programme.name}' updated successfully.")
        return redirect("programmes:list")
    return render(
        request,
        "programmes/programme_form.html",
        {"form": form, "title": f"Edit {programme.name}", "is_edit": True, "programme": programme},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
@require_POST
def programme_delete(request, pk: int):
    """Soft-delete (archive) a programme."""
    programme = get_object_or_404(Programme, pk=pk, is_deleted=False)
    if programme.students.filter(is_deleted=False).exists():
        messages.error(request, "Cannot archive a programme with existing student records.")
        return redirect("programmes:list")
    programme.is_deleted = True
    programme.is_active = False
    programme.save(update_fields=["is_deleted", "is_active", "updated_at"])
    log_audit_event(
        action=AuditLog.Action.ARCHIVE,
        model_name="Programme",
        object_id=str(programme.pk),
        object_repr=str(programme),
        request=request,
    )
    messages.success(request, f"Programme '{programme.name}' archived.")
    return redirect("programmes:list")


@role_required(*FACULTY_AND_ADMIN_ROLES)
@require_POST
def programme_restore(request, pk: int):
    """Restore (unarchive) an archived programme."""
    programme = get_object_or_404(Programme, pk=pk, is_deleted=True)
    programme.is_deleted = False
    programme.is_active = True
    programme.save(update_fields=["is_deleted", "is_active", "updated_at"])
    log_audit_event(
        action=AuditLog.Action.UPDATE,
        model_name="Programme",
        object_id=str(programme.pk),
        object_repr=f"Restored: {programme}",
        request=request,
    )
    messages.success(request, f"Programme '{programme.name}' restored.")
    return redirect("programmes:list")
