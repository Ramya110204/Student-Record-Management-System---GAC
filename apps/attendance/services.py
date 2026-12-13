"""Attendance calculation and permission services."""

from decimal import Decimal, ROUND_HALF_UP
from django.db.models import Count, Q

from apps.accounts.models import SystemSetting, User
from apps.attendance.models import Attendance
from apps.curriculum.models import Curriculum


def calculate_attendance_percentage(present_count: int, total_count: int) -> Decimal:
    """Compute Attendance Percentage = (Present Classes / Total Conducted Classes) * 100."""
    if total_count <= 0:
        return Decimal("0.00")
    pct = (Decimal(present_count) / Decimal(total_count)) * Decimal("100")
    return pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def get_attendance_status_badge(percentage: Decimal) -> dict[str, str]:
    """Return status indicator label and Bootstrap badge class based on configured threshold."""
    sys_setting = SystemSetting.objects.first()
    threshold = sys_setting.min_attendance_percentage if sys_setting else Decimal("75.00")
    if percentage >= threshold:
        return {"label": "Satisfactory", "badge": "success"}
    if percentage >= threshold - Decimal("10.00"):
        return {"label": "Borderline", "badge": "warning"}
    return {"label": "Shortage", "badge": "danger"}


def get_student_attendance_summary(student, semester_number: int | None = None) -> dict:
    """Calculate overall and subject-wise attendance summary for a student."""
    qs = Attendance.objects.filter(student=student).select_related("subject")
    if semester_number:
        qs = qs.filter(semester_number=semester_number)

    agg = qs.aggregate(
        total=Count("id"),
        present=Count("id", filter=Q(status=Attendance.Status.PRESENT)),
        absent=Count("id", filter=Q(status=Attendance.Status.ABSENT)),
        on_duty=Count("id", filter=Q(status=Attendance.Status.ON_DUTY)),
        leave=Count("id", filter=Q(status=Attendance.Status.LEAVE)),
    )
    total = agg["total"] or 0
    present = agg["present"] or 0
    pct = calculate_attendance_percentage(present, total)
    indicator = get_attendance_status_badge(pct)

    subject_rows = []
    grouped = (
        qs.values("subject_id", "subject__code", "subject__name")
        .annotate(
            total=Count("id"),
            present=Count("id", filter=Q(status=Attendance.Status.PRESENT)),
            absent=Count("id", filter=Q(status=Attendance.Status.ABSENT)),
            on_duty=Count("id", filter=Q(status=Attendance.Status.ON_DUTY)),
            leave=Count("id", filter=Q(status=Attendance.Status.LEAVE)),
        )
        .order_by("subject__code")
    )
    for row in grouped:
        subj_pct = calculate_attendance_percentage(row["present"], row["total"])
        subject_rows.append(
            {
                **row,
                "percentage": subj_pct,
                "indicator": get_attendance_status_badge(subj_pct),
            }
        )

    return {
        "total": total,
        "present": present,
        "absent": agg["absent"] or 0,
        "on_duty": agg["on_duty"] or 0,
        "leave": agg["leave"] or 0,
        "percentage": pct,
        "indicator": indicator,
        "subjects": subject_rows,
    }


def get_authorized_curricula_for_user(user: User):
    """Return active Curriculum items the user is authorized to manage attendance/marks for."""
    qs = Curriculum.objects.filter(is_active=True).select_related(
        "programme", "programme__department", "subject", "academic_year"
    )
    if user.is_superuser or user.is_admin_level:
        return qs
    if user.is_department_head:
        if user.department_id:
            return qs.filter(programme__department_id=user.department_id)
        return qs.none()
    if user.is_faculty:
        faculty = getattr(user, "faculty_profile", None)
        if not faculty:
            return qs.none()
        return qs.filter(
            faculty_assignments__faculty=faculty,
            faculty_assignments__is_active=True,
        ).distinct()
    return qs.none()
