from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.academics.forms import AcademicYearForm, SemesterForm
from apps.academics.models import AcademicYear, Semester
from apps.accounts.permissions import FACULTY_AND_ADMIN_ROLES, STAFF_ROLES, role_required
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event


@role_required(*STAFF_ROLES)
def academic_year_list(request):
    """List academic years."""
    years = AcademicYear.objects.all()
    return render(request, "academics/academic_year_list.html", {"academic_years": years})


@role_required(*FACULTY_AND_ADMIN_ROLES)
def academic_year_create(request):
    """Create a new academic year."""
    form = AcademicYearForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        year = form.save()
        log_audit_event(
            action=AuditLog.Action.CREATE,
            model_name="AcademicYear",
            object_id=str(year.pk),
            object_repr=str(year),
            request=request,
        )
        messages.success(request, f"Academic Year '{year.name}' created.")
        return redirect("academics:year_list")
    return render(
        request,
        "academics/academic_year_form.html",
        {"form": form, "title": "Add Academic Year"},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def academic_year_edit(request, pk: int):
    """Edit an academic year."""
    year = get_object_or_404(AcademicYear, pk=pk)
    form = AcademicYearForm(request.POST or None, instance=year)
    if request.method == "POST" and form.is_valid():
        year = form.save()
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            model_name="AcademicYear",
            object_id=str(year.pk),
            object_repr=str(year),
            request=request,
        )
        messages.success(request, f"Academic Year '{year.name}' updated.")
        return redirect("academics:year_list")
    return render(
        request,
        "academics/academic_year_form.html",
        {"form": form, "title": f"Edit Academic Year: {year.name}"},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
@require_POST
def academic_year_set_current(request, pk: int):
    """Set a given academic year as the active current academic year."""
    year = get_object_or_404(AcademicYear, pk=pk)
    with transaction.atomic():
        AcademicYear.objects.filter(is_current=True).update(is_current=False)
        year.is_current = True
        year.is_active = True
        year.save(update_fields=["is_current", "is_active", "updated_at"])
    log_audit_event(
        action=AuditLog.Action.UPDATE,
        model_name="AcademicYear",
        object_id=str(year.pk),
        object_repr=f"Set current: {year.name}",
        request=request,
    )
    messages.success(request, f"'{year.name}' is now the current academic year.")
    return redirect("academics:year_list")


@role_required(*STAFF_ROLES)
def semester_list(request):
    """List semesters with optional academic year filter."""
    qs = Semester.objects.select_related("academic_year").all()
    year_id = request.GET.get("academic_year", "").strip()
    if year_id.isdigit():
        qs = qs.filter(academic_year_id=int(year_id))
    else:
        year_id = ""

    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "academics/semester_list.html",
        {
            "page_obj": page_obj,
            "academic_years": AcademicYear.objects.all(),
            "selected_year": year_id,
        },
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def semester_create(request):
    """Create a semester."""
    form = SemesterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        sem = form.save()
        log_audit_event(
            action=AuditLog.Action.CREATE,
            model_name="Semester",
            object_id=str(sem.pk),
            object_repr=str(sem),
            request=request,
        )
        messages.success(request, f"Semester '{sem}' created.")
        return redirect("academics:semester_list")
    return render(
        request,
        "academics/semester_form.html",
        {"form": form, "title": "Add Semester"},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
def semester_edit(request, pk: int):
    """Edit an existing semester."""
    sem = get_object_or_404(Semester, pk=pk)
    form = SemesterForm(request.POST or None, instance=sem)
    if request.method == "POST" and form.is_valid():
        sem = form.save()
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            model_name="Semester",
            object_id=str(sem.pk),
            object_repr=str(sem),
            request=request,
        )
        messages.success(request, f"Semester '{sem}' updated.")
        return redirect("academics:semester_list")
    return render(
        request,
        "academics/semester_form.html",
        {"form": form, "title": f"Edit {sem}"},
    )


@role_required(*FACULTY_AND_ADMIN_ROLES)
@require_POST
def semester_delete(request, pk: int):
    """Delete an existing semester."""
    sem = get_object_or_404(Semester, pk=pk)
    sem_pk = str(sem.pk)
    sem_repr = str(sem)
    next_year = request.POST.get("academic_year", "").strip()
    try:
        sem.delete()
    except ProtectedError:
        messages.error(
            request,
            f"Cannot delete '{sem_repr}' because related academic records depend on it.",
        )
    else:
        log_audit_event(
            action=AuditLog.Action.DELETE,
            model_name="Semester",
            object_id=sem_pk,
            object_repr=sem_repr,
            request=request,
        )
        messages.success(request, f"Semester '{sem_repr}' deleted.")
    if next_year.isdigit():
        return redirect(f"{reverse('academics:semester_list')}?academic_year={next_year}")
    return redirect("academics:semester_list")
