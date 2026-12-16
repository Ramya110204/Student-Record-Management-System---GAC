from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import FACULTY_AND_ADMIN_ROLES, STAFF_ROLES, role_required
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.departments.forms import DepartmentForm
from apps.departments.models import Department


@role_required(*STAFF_ROLES)
def department_list(request):
    """List departments with search, status filter, and live counts."""
    qs = Department.objects.select_related("head").annotate(
        programme_count=Count("programmes", filter=Q(programmes__is_deleted=False), distinct=True),
        student_count=Count(
            "students",
            filter=Q(students__is_deleted=False),
            distinct=True,
        ),
        faculty_count=Count("faculty_members", filter=Q(faculty_members__is_deleted=False), distinct=True),
    )

    if request.user.is_department_head and request.user.department_id:
        qs = qs.filter(pk=request.user.department_id)

    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()

    if status == "archived":
        qs = qs.filter(is_deleted=True)
    elif status == "active":
        qs = qs.filter(is_deleted=False, is_active=True)
    elif status == "inactive":
        qs = qs.filter(is_deleted=False, is_active=False)

    if query:
        qs = qs.filter(
            Q(name__icontains=query)
            | Q(code__icontains=query)
            | Q(short_name__icontains=query)
        )

    paginator = Paginator(qs.order_by("is_deleted", "name"), 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "departments/department_list.html",
        {"page_obj": page_obj, "query": query, "status": status},
    )


@role_required(*STAFF_ROLES)
def department_detail(request, pk: int):
    """Display department overview including programmes and faculty."""
    dept = get_object_or_404(Department.objects.select_related("head"), pk=pk, is_deleted=False)
    programmes = dept.programmes.filter(is_deleted=False).order_by("academic_level", "name")
    faculty_members = dept.faculty_members.filter(is_deleted=False).select_related("user")
    return render(
        request,
        "departments/department_detail.html",
        {
            "department": dept,
            "programmes": programmes,
            "faculty_members": faculty_members,
        },
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def department_create(request):
    """Create a new academic department."""
    form = DepartmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        dept = form.save()
        log_audit_event(
            action=AuditLog.Action.CREATE,
            model_name="Department",
            object_id=str(dept.pk),
            object_repr=str(dept),
            request=request,
        )
        messages.success(request, f"Department '{dept.name}' created successfully.")
        return redirect("departments:list")
    return render(
        request,
        "departments/department_form.html",
        {"form": form, "title": "Add Department", "is_edit": False},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def department_edit(request, pk: int):
    """Update an existing department."""
    dept = get_object_or_404(Department, pk=pk, is_deleted=False)
    form = DepartmentForm(request.POST or None, instance=dept)
    if request.method == "POST" and form.is_valid():
        dept = form.save()
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            model_name="Department",
            object_id=str(dept.pk),
            object_repr=str(dept),
            request=request,
        )
        messages.success(request, f"Department '{dept.name}' updated successfully.")
        return redirect("departments:list")
    return render(
        request,
        "departments/department_form.html",
        {"form": form, "title": f"Edit {dept.name}", "is_edit": True, "department": dept},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
@require_POST
def department_delete(request, pk: int):
    """Soft-delete (archive) a department."""
    dept = get_object_or_404(Department, pk=pk, is_deleted=False)
    if dept.students.filter(is_deleted=False).exists():
        messages.error(request, "Cannot archive a department that still has active student records.")
        return redirect("departments:list")
    dept.is_deleted = True
    dept.is_active = False
    dept.save(update_fields=["is_deleted", "is_active", "updated_at"])
    log_audit_event(
        action=AuditLog.Action.ARCHIVE,
        model_name="Department",
        object_id=str(dept.pk),
        object_repr=str(dept),
        request=request,
    )
    messages.success(request, f"Department '{dept.name}' archived.")
    return redirect("departments:list")


@role_required(*FACULTY_AND_ADMIN_ROLES)
@require_POST
def department_restore(request, pk: int):
    """Restore (unarchive) an archived department."""
    dept = get_object_or_404(Department, pk=pk, is_deleted=True)
    dept.is_deleted = False
    dept.is_active = True
    dept.save(update_fields=["is_deleted", "is_active", "updated_at"])
    log_audit_event(
        action=AuditLog.Action.UPDATE,
        model_name="Department",
        object_id=str(dept.pk),
        object_repr=f"Restored: {dept}",
        request=request,
    )
    messages.success(request, f"Department '{dept.name}' restored.")
    return redirect("departments:list")
