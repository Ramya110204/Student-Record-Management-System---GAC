"""Analytics, report generation, and CSV/XLSX/PDF export services."""

import csv
import io
from django.db.models import Avg, Count, Q
from django.http import HttpResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.attendance.models import Attendance
from apps.attendance.services import calculate_attendance_percentage, get_authorized_curricula_for_user
from apps.departments.models import Department
from apps.examinations.models import Result
from apps.faculty.models import Faculty
from apps.programmes.models import Programme
from apps.students.models import Student
from apps.students.services import get_scoped_students_queryset


def get_dashboard_analytics(user) -> dict:
    """Compute live MySQL summary metrics and Chart.js datasets scoped by user role."""
    students_qs = get_scoped_students_queryset(user)

    dept_qs = Department.objects.filter(is_deleted=False, is_active=True)
    prog_qs = Programme.objects.filter(is_deleted=False, is_active=True)
    faculty_qs = Faculty.objects.filter(is_deleted=False, is_active=True)
    attendance_qs = Attendance.objects.filter(student__in=students_qs)
    results_qs = Result.objects.filter(student__in=students_qs)

    if user.is_department_head and user.department_id:
        dept_qs = dept_qs.filter(pk=user.department_id)
        prog_qs = prog_qs.filter(department_id=user.department_id)
        faculty_qs = faculty_qs.filter(department_id=user.department_id)
    elif user.is_faculty:
        faculty = getattr(user, "faculty_profile", None)
        if faculty:
            dept_qs = dept_qs.filter(pk=faculty.department_id)
            auth_curricula = get_authorized_curricula_for_user(user)
            prog_qs = prog_qs.filter(pk__in=auth_curricula.values("programme_id")).distinct()
            faculty_qs = faculty_qs.filter(pk=faculty.pk)
            attendance_qs = attendance_qs.filter(
                subject_id__in=auth_curricula.values("subject_id")
            )

    student_agg = students_qs.aggregate(
        total_students=Count("id"),
        total_ug_students=Count("id", filter=Q(academic_level=Programme.AcademicLevel.UG)),
        total_pg_students=Count("id", filter=Q(academic_level=Programme.AcademicLevel.PG)),
        active_students=Count("id", filter=Q(student_status=Student.StudentStatus.ACTIVE)),
        graduated_students=Count("id", filter=Q(student_status=Student.StudentStatus.GRADUATED)),
    )

    cards = {
        "total_students": student_agg["total_students"] or 0,
        "total_ug_students": student_agg["total_ug_students"] or 0,
        "total_pg_students": student_agg["total_pg_students"] or 0,
        "total_departments": dept_qs.count(),
        "total_programmes": prog_qs.count(),
        "total_faculty": faculty_qs.count(),
        "active_students": student_agg["active_students"] or 0,
        "graduated_students": student_agg["graduated_students"] or 0,
    }

    # 1. Department-wise student distribution
    dept_dist = list(
        students_qs.values("department_id", "department__short_name", "department__name")
        .annotate(total=Count("id"))
        .order_by("-total")
    )
    dept_ids = [d["department_id"] for d in dept_dist]
    dept_labels = [d["department__short_name"] or d["department__name"] for d in dept_dist]
    dept_counts = [d["total"] for d in dept_dist]

    # 2. UG vs PG student distribution
    ug_pg_counts = [cards["total_ug_students"], cards["total_pg_students"]]

    # 3. Programme-wise student count (top 12 for readability)
    prog_dist = list(
        students_qs.values("programme_id", "programme__code", "programme__name")
        .annotate(total=Count("id"))
        .order_by("-total")[:12]
    )
    prog_ids = [p["programme_id"] for p in prog_dist]
    prog_labels = [p["programme__name"] for p in prog_dist]
    prog_counts = [p["total"] for p in prog_dist]

    # 4. Semester-wise performance (average percentage)
    sem_perf = list(
        results_qs.values("examination__semester_number")
        .annotate(avg_pct=Avg("percentage"))
        .order_by("examination__semester_number")
    )
    sem_numbers = [s["examination__semester_number"] for s in sem_perf]
    sem_labels = [f"Sem {s['examination__semester_number']}" for s in sem_perf]
    sem_scores = [round(float(s["avg_pct"] or 0), 2) for s in sem_perf]

    # 5. Attendance overview
    att_agg = attendance_qs.aggregate(
        present=Count("id", filter=Q(status=Attendance.Status.PRESENT)),
        absent=Count("id", filter=Q(status=Attendance.Status.ABSENT)),
        on_duty=Count("id", filter=Q(status=Attendance.Status.ON_DUTY)),
        leave=Count("id", filter=Q(status=Attendance.Status.LEAVE)),
    )
    att_counts = [
        att_agg["present"] or 0,
        att_agg["absent"] or 0,
        att_agg["on_duty"] or 0,
        att_agg["leave"] or 0,
    ]

    # 6. Pass vs Fail statistics
    res_agg = results_qs.aggregate(
        passed=Count("id", filter=Q(result_status=Result.ResultStatus.PASS)),
        failed=Count("id", filter=Q(result_status=Result.ResultStatus.FAIL)),
    )
    pass_fail_counts = [res_agg["passed"] or 0, res_agg["failed"] or 0]

    return {
        "cards": cards,
        "charts": {
            "department": {"ids": dept_ids, "labels": dept_labels, "data": dept_counts},
            "ug_pg": {
                "levels": [Programme.AcademicLevel.UG, Programme.AcademicLevel.PG],
                "labels": ["Undergraduate (UG)", "Postgraduate (PG)"],
                "data": ug_pg_counts,
            },
            "programme": {"ids": prog_ids, "labels": prog_labels, "data": prog_counts},
            "semester_performance": {
                "semesters": sem_numbers,
                "labels": sem_labels,
                "data": sem_scores,
            },
            "attendance": {
                "statuses": [
                    Attendance.Status.PRESENT,
                    Attendance.Status.ABSENT,
                    Attendance.Status.ON_DUTY,
                    Attendance.Status.LEAVE,
                ],
                "labels": ["Present", "Absent", "On Duty", "Leave"],
                "data": att_counts,
            },
            "pass_fail": {
                "statuses": [Result.ResultStatus.PASS, Result.ResultStatus.FAIL],
                "labels": ["Pass", "Fail"],
                "data": pass_fail_counts,
            },
        },
    }


REPORT_TYPES = [
    ("student_master", "Student Master Report"),
    ("department_wise", "Department-wise Student Report"),
    ("programme_wise", "Programme-wise Student Report"),
    ("ug_pg", "UG and PG Distribution Report"),
    ("semester_wise", "Semester-wise Student Report"),
    ("attendance", "Attendance Report"),
    ("examination", "Examination Report"),
    ("performance", "Academic Performance Report"),
]


def build_report_dataset(report_type: str, user, filters: dict) -> tuple[str, list[str], list[list]]:
    """Build report title, column headers, and row values from live MySQL queries."""
    students_qs = get_scoped_students_queryset(user)

    dept_id = filters.get("department")
    prog_id = filters.get("programme")
    level = filters.get("academic_level")
    year_id = filters.get("academic_year")
    semester = filters.get("semester")
    status = filters.get("status")

    if dept_id:
        students_qs = students_qs.filter(department_id=dept_id)
    if prog_id:
        students_qs = students_qs.filter(programme_id=prog_id)
    if level:
        students_qs = students_qs.filter(academic_level=level)
    if year_id:
        students_qs = students_qs.filter(academic_year_id=year_id)
    if semester:
        students_qs = students_qs.filter(current_semester=semester)
    if status:
        students_qs = students_qs.filter(student_status=status)

    if report_type == "department_wise":
        rows = [
            [
                r["department__code"],
                r["department__name"],
                r["total"],
                r["ug_count"],
                r["pg_count"],
                r["active_count"],
                r["graduated_count"],
            ]
            for r in students_qs.values("department__code", "department__name")
            .annotate(
                total=Count("id"),
                ug_count=Count("id", filter=Q(academic_level="UG")),
                pg_count=Count("id", filter=Q(academic_level="PG")),
                active_count=Count("id", filter=Q(student_status="ACTIVE")),
                graduated_count=Count("id", filter=Q(student_status="GRADUATED")),
            )
            .order_by("department__name")
        ]
        return (
            "Department-wise Student Report",
            ["Code", "Department", "Total Students", "UG", "PG", "Active", "Graduated"],
            rows,
        )

    if report_type == "programme_wise":
        rows = [
            [
                r["programme__code"],
                r["programme__name"],
                r["programme__department__name"],
                r["programme__academic_level"],
                r["total"],
                r["active_count"],
            ]
            for r in students_qs.values(
                "programme__code",
                "programme__name",
                "programme__department__name",
                "programme__academic_level",
            )
            .annotate(
                total=Count("id"),
                active_count=Count("id", filter=Q(student_status="ACTIVE")),
            )
            .order_by("programme__academic_level", "programme__name")
        ]
        return (
            "Programme-wise Student Report",
            ["Code", "Programme", "Department", "Level", "Total Students", "Active"],
            rows,
        )

    if report_type == "ug_pg":
        rows = [
            [
                r["academic_level"],
                r["total"],
                r["active_count"],
                r["graduated_count"],
                r["discontinued_count"],
            ]
            for r in students_qs.values("academic_level")
            .annotate(
                total=Count("id"),
                active_count=Count("id", filter=Q(student_status="ACTIVE")),
                graduated_count=Count("id", filter=Q(student_status="GRADUATED")),
                discontinued_count=Count("id", filter=Q(student_status="DISCONTINUED")),
            )
            .order_by("academic_level")
        ]
        return (
            "UG and PG Summary Report",
            ["Academic Level", "Total", "Active", "Graduated", "Discontinued"],
            rows,
        )

    if report_type == "semester_wise":
        rows = [
            [
                f"Semester {r['current_semester']}",
                r["academic_level"],
                r["programme__name"],
                r["total"],
            ]
            for r in students_qs.values("current_semester", "academic_level", "programme__name")
            .annotate(total=Count("id"))
            .order_by("current_semester", "programme__name")
        ]
        return (
            "Semester-wise Student Report",
            ["Semester", "Level", "Programme", "Student Count"],
            rows,
        )

    if report_type == "attendance":
        att_qs = (
            Attendance.objects.filter(student__in=students_qs)
            .values(
                "student__register_number",
                "student__first_name",
                "student__last_name",
                "student__programme__code",
                "semester_number",
            )
            .annotate(
                total=Count("id"),
                present=Count("id", filter=Q(status=Attendance.Status.PRESENT)),
                absent=Count("id", filter=Q(status=Attendance.Status.ABSENT)),
                on_duty=Count("id", filter=Q(status=Attendance.Status.ON_DUTY)),
                leave=Count("id", filter=Q(status=Attendance.Status.LEAVE)),
            )
            .order_by("student__register_number")
        )
        rows = []
        for r in att_qs:
            pct = calculate_attendance_percentage(r["present"], r["total"])
            rows.append(
                [
                    r["student__register_number"],
                    f"{r['student__first_name']} {r['student__last_name']}".strip(),
                    r["student__programme__code"],
                    f"Sem {r['semester_number']}",
                    r["total"],
                    r["present"],
                    r["absent"],
                    r["on_duty"],
                    r["leave"],
                    f"{pct}%",
                ]
            )
        return (
            "Attendance Report",
            [
                "Register No",
                "Student Name",
                "Programme",
                "Semester",
                "Conducted",
                "Present",
                "Absent",
                "On Duty",
                "Leave",
                "Percentage",
            ],
            rows,
        )

    if report_type in ("examination", "performance"):
        res_qs = (
            Result.objects.filter(student__in=students_qs)
            .select_related("student", "examination", "examination__programme", "examination__academic_year")
            .order_by("-examination__semester_number", "student__register_number")
        )
        rows = [
            [
                res.student.register_number,
                res.student.full_name,
                res.examination.programme.code,
                f"Sem {res.examination.semester_number}",
                res.examination.name,
                res.examination.get_exam_type_display(),
                f"{res.total_marks_obtained} / {res.total_max_marks}",
                f"{res.percentage}%",
                res.overall_grade,
                res.get_result_status_display(),
                "Published" if res.is_published else "Draft",
            ]
            for res in res_qs
        ]
        title = (
            "Examination Report" if report_type == "examination" else "Academic Performance Report"
        )
        return (
            title,
            [
                "Register No",
                "Student Name",
                "Programme",
                "Semester",
                "Examination",
                "Type",
                "Marks",
                "Percentage",
                "Grade",
                "Status",
                "Publication",
            ],
            rows,
        )

    # Default: student_master
    rows = [
        [
            s.register_number,
            s.student_id,
            s.full_name,
            s.email,
            s.mobile_number,
            s.academic_level,
            s.department.display_short_name,
            s.programme.name,
            "—" if s.student_status == Student.StudentStatus.GRADUATED else f"Sem {s.current_semester}",
            s.graduation_batch if s.student_status == Student.StudentStatus.GRADUATED else s.academic_year.name,
            s.get_student_status_display(),
        ]
        for s in students_qs.order_by("register_number")
    ]
    return (
        "Student Master Report",
        [
            "Register No",
            "Student ID",
            "Full Name",
            "Email",
            "Mobile",
            "Level",
            "Department",
            "Programme",
            "Semester",
            "Academic Year",
            "Status",
        ],
        rows,
    )


def export_csv_response(filename: str, headers: list[str], rows: list[list]) -> HttpResponse:
    """Stream a UTF-8 CSV download response."""
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
    writer = csv.writer(response)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    return response


def export_xlsx_response(filename: str, title: str, headers: list[str], rows: list[list]) -> HttpResponse:
    """Generate and return a styled Excel (.xlsx) workbook download."""
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]

    ws.append([title])
    ws["A1"].font = Font(size=14, bold=True, color="1B365D")
    ws.append([])
    ws.append(headers)

    header_fill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=3, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for row in rows:
        ws.append([str(val) for val in row])

    for col in ws.columns:
        max_len = max((len(str(cell.value or "")) for cell in col), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}.xlsx"'
    return response


def export_pdf_response(filename: str, title: str, headers: list[str], rows: list[list]) -> HttpResponse:
    """Generate and return a clean landscape A4 PDF report using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=24,
        rightMargin=24,
        topMargin=24,
        bottomMargin=24,
    )
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b>{title}</b>", styles["Title"]),
        Spacer(1, 10),
    ]

    table_data = [headers] + [[str(cell) for cell in row] for row in rows]
    if len(table_data) == 1:
        table_data.append(["No records found"] + [""] * (len(headers) - 1))

    table = Table(table_data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B365D")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)

    pdf_bytes = buffer.getvalue()
    buffer.close()

    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}.pdf"'
    return response
