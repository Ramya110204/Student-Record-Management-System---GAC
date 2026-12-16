import json
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render

from apps.accounts.permissions import STAFF_ROLES, role_required
from apps.academics.models import AcademicYear
from apps.attendance.services import get_student_attendance_summary
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.departments.models import Department
from apps.examinations.models import Result
from apps.programmes.models import Programme
from apps.reports.services import (
    REPORT_TYPES,
    build_report_dataset,
    export_csv_response,
    export_pdf_response,
    export_xlsx_response,
    get_dashboard_analytics,
)
from apps.students.models import Student
from apps.students.services import get_scoped_students_queryset


@login_required
def dashboard(request):
    """Render role-appropriate live MySQL dashboard."""
    if request.user.is_student:
        student = Student.objects.filter(user=request.user, is_deleted=False).select_related(
            "department", "programme", "academic_year"
        ).first()
        if not student:
            return render(request, "dashboard/student_dashboard.html", {"student": None})
        attendance_summary = get_student_attendance_summary(student, student.current_semester)
        published_results = (
            Result.objects.filter(
                student=student,
                is_published=True,
                examination__is_published=True,
            )
            .select_related("examination", "examination__academic_year")
            .order_by("-examination__semester_number")
        )
        enrolled_subjects = student.subject_enrollments.filter(
            curriculum__semester_number=student.current_semester
        ).select_related("curriculum__subject")
        return render(
            request,
            "dashboard/student_dashboard.html",
            {
                "student": student,
                "attendance_summary": attendance_summary,
                "published_results": published_results,
                "enrolled_subjects": enrolled_subjects,
            },
        )

    analytics = get_dashboard_analytics(request.user, include_extended=False)
    recent_students = get_scoped_students_queryset(request.user).order_by("-created_at")[:6]
    return render(
        request,
        "dashboard/index.html",
        {
            "cards": analytics["cards"],
            "charts_json": json.dumps(analytics["charts"]),
            "recent_students": recent_students,
        },
    )


@role_required(*STAFF_ROLES)
def global_search(request):
    """Global student search by name, register number, email, department, or programme."""
    query = request.GET.get("q", "").strip()
    students = get_scoped_students_queryset(request.user)
    if query:
        students = students.filter(
            Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(register_number__icontains=query)
            | Q(student_id__icontains=query)
            | Q(email__icontains=query)
            | Q(department__name__icontains=query)
            | Q(programme__name__icontains=query)
        )
    else:
        students = students.none()

    paginator = Paginator(students.order_by("register_number"), 20)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "reports/global_search.html",
        {"page_obj": page_obj, "query": query},
    )


@role_required(*STAFF_ROLES)
def reports_view(request):
    """Filterable, printable, and exportable (CSV/XLSX/PDF) reports center."""
    report_type = request.GET.get("report_type", "student_master").strip()
    export_format = request.GET.get("export", "").strip().lower()

    filters = {
        "department": request.GET.get("department", "").strip(),
        "programme": request.GET.get("programme", "").strip(),
        "academic_level": request.GET.get("academic_level", "").strip(),
        "academic_year": request.GET.get("academic_year", "").strip(),
        "semester": request.GET.get("semester", "").strip(),
        "status": request.GET.get("status", "").strip(),
    }

    title, headers, rows = build_report_dataset(report_type, request.user, filters)

    if export_format in ("csv", "xlsx", "pdf"):
        log_audit_event(
            action=AuditLog.Action.EXPORT,
            model_name="Report",
            object_id=report_type,
            object_repr=f"Exported {title} as {export_format.upper()} ({len(rows)} rows)",
            request=request,
        )
        safe_name = f"srms_{report_type}"
        if export_format == "csv":
            return export_csv_response(safe_name, headers, rows)
        if export_format == "xlsx":
            return export_xlsx_response(safe_name, title, headers, rows)
        return export_pdf_response(safe_name, title, headers, rows)

    return render(
        request,
        "reports/reports.html",
        {
            "report_types": REPORT_TYPES,
            "selected_report": report_type,
            "report_title": title,
            "headers": headers,
            "rows": rows,
            "departments": Department.objects.filter(is_deleted=False).order_by("name"),
            "programmes": Programme.objects.filter(is_deleted=False).order_by("name"),
            "academic_years": AcademicYear.objects.all(),
            "level_choices": Programme.AcademicLevel.choices,
            "status_choices": Student.StudentStatus.choices,
            "filters": filters,
        },
    )
