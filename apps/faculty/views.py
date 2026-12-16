from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.permissions import ADMIN_ROLES, HOD_AND_ADMIN_ROLES, STAFF_ROLES, role_required
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.departments.models import Department
from apps.faculty.forms import FacultyForm, FacultySubjectAssignmentForm
from apps.faculty.models import Faculty, FacultySubjectAssignment


@role_required(*STAFF_ROLES)
def faculty_list(request):
    """List faculty members filtered by department and search query."""
    qs = Faculty.objects.filter(is_deleted=False).select_related("user", "department")

    if request.user.is_department_head and request.user.department_id:
        qs = qs.filter(department_id=request.user.department_id)

    query = request.GET.get("q", "").strip()
    dept_id = request.GET.get("department", "").strip()

    if query:
        qs = qs.filter(
            Q(employee_id__icontains=query)
            | Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
            | Q(email__icontains=query)
        )
    if dept_id.isdigit():
        qs = qs.filter(department_id=int(dept_id))
    else:
        dept_id = ""

    paginator = Paginator(qs.order_by("user__first_name", "employee_id"), 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "faculty/faculty_list.html",
        {
            "page_obj": page_obj,
            "departments": Department.objects.filter(is_deleted=False).order_by("name"),
            "filters": {"q": query, "department": dept_id},
        },
    )


@role_required(*STAFF_ROLES)
def faculty_detail(request, pk: int):
    """View faculty profile and assigned subjects."""
    faculty = get_object_or_404(
        Faculty.objects.select_related("user", "department"), pk=pk, is_deleted=False
    )
    assignments = faculty.subject_assignments.select_related(
        "curriculum__programme",
        "curriculum__subject",
        "curriculum__academic_year",
    )
    return render(
        request,
        "faculty/faculty_detail.html",
        {"faculty": faculty, "assignments": assignments},
    )


@role_required(*ADMIN_ROLES)
def faculty_create(request):
    """Create a new faculty profile and user account."""
    form = FacultyForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        faculty = form.save()
        log_audit_event(
            action=AuditLog.Action.CREATE,
            model_name="Faculty",
            object_id=str(faculty.pk),
            object_repr=str(faculty),
            request=request,
        )
        messages.success(request, f"Faculty '{faculty.full_name}' created.")
        return redirect("faculty:list")
    return render(
        request,
        "faculty/faculty_form.html",
        {"form": form, "title": "Add Faculty Member", "is_edit": False},
    )


@role_required(*ADMIN_ROLES)
def faculty_edit(request, pk: int):
    """Edit an existing faculty profile."""
    faculty = get_object_or_404(Faculty.objects.select_related("user"), pk=pk, is_deleted=False)
    form = FacultyForm(request.POST or None, instance=faculty)
    if request.method == "POST" and form.is_valid():
        faculty = form.save()
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            model_name="Faculty",
            object_id=str(faculty.pk),
            object_repr=str(faculty),
            request=request,
        )
        messages.success(request, f"Faculty '{faculty.full_name}' updated.")
        return redirect("faculty:list")
    return render(
        request,
        "faculty/faculty_form.html",
        {"form": form, "title": f"Edit Faculty: {faculty.full_name}", "is_edit": True, "faculty": faculty},
    )


@role_required(*ADMIN_ROLES)
@require_POST
def faculty_delete(request, pk: int):
    """Archive a faculty member and deactivate their login."""
    faculty = get_object_or_404(Faculty.objects.select_related("user"), pk=pk, is_deleted=False)
    faculty.is_deleted = True
    faculty.is_active = False
    faculty.save(update_fields=["is_deleted", "is_active", "updated_at"])
    faculty.user.is_active = False
    faculty.user.save(update_fields=["is_active", "updated_at"])
    log_audit_event(
        action=AuditLog.Action.ARCHIVE,
        model_name="Faculty",
        object_id=str(faculty.pk),
        object_repr=str(faculty),
        request=request,
    )
    messages.success(request, f"Faculty '{faculty.full_name}' archived.")
    return redirect("faculty:list")


@role_required(*HOD_AND_ADMIN_ROLES)
def assignment_create(request):
    """Assign a subject in a curriculum to a faculty member."""
    form = FacultySubjectAssignmentForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        assignment = form.save()
        log_audit_event(
            action=AuditLog.Action.CREATE,
            model_name="FacultySubjectAssignment",
            object_id=str(assignment.pk),
            object_repr=str(assignment),
            request=request,
        )
        messages.success(request, "Subject assigned to faculty member.")
        return redirect("faculty:detail", pk=assignment.faculty_id)
    return render(
        request,
        "faculty/assignment_form.html",
        {"form": form, "title": "Assign Subject to Faculty"},
    )


@role_required(*HOD_AND_ADMIN_ROLES)
@require_POST
def assignment_delete(request, pk: int):
    """Remove a faculty subject assignment."""
    assignment = get_object_or_404(FacultySubjectAssignment, pk=pk)
    faculty_id = assignment.faculty_id
    repr_str = str(assignment)
    assignment.delete()
    log_audit_event(
        action=AuditLog.Action.DELETE,
        model_name="FacultySubjectAssignment",
        object_id=str(pk),
        object_repr=repr_str,
        request=request,
    )
    messages.success(request, "Subject assignment removed.")
    return redirect("faculty:detail", pk=faculty_id)
