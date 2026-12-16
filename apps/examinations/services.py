"""Grading, marks calculation, and result publication services."""

from decimal import Decimal, ROUND_HALF_UP
from collections import defaultdict
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import SystemSetting
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.examinations.models import Examination, GradingRule, Marks, Result


DEFAULT_GRADING_SCALE = [
    ("O", Decimal("90.00"), Decimal("100.00"), Decimal("10.00"), True, "Outstanding"),
    ("A+", Decimal("80.00"), Decimal("89.99"), Decimal("9.00"), True, "Excellent"),
    ("A", Decimal("70.00"), Decimal("79.99"), Decimal("8.00"), True, "Very Good"),
    ("B+", Decimal("60.00"), Decimal("69.99"), Decimal("7.00"), True, "Good"),
    ("B", Decimal("50.00"), Decimal("59.99"), Decimal("6.00"), True, "Above Average"),
    ("C", Decimal("40.00"), Decimal("49.99"), Decimal("5.00"), True, "Average / Pass"),
    ("F", Decimal("0.00"), Decimal("39.99"), Decimal("0.00"), False, "Fail"),
]


def ensure_default_grading_rules() -> None:
    """Populate default grading rules if none exist."""
    if not GradingRule.objects.exists():
        GradingRule.objects.bulk_create(
            [
                GradingRule(
                    grade=grade,
                    min_percentage=min_p,
                    max_percentage=max_p,
                    grade_point=gp,
                    is_passing=is_pass,
                    description=desc,
                )
                for grade, min_p, max_p, gp, is_pass, desc in DEFAULT_GRADING_SCALE
            ]
        )
        cache.delete("srms_grading_rules")


def get_cached_grading_rules() -> list[GradingRule]:
    """Return cached grading rules sorted descending by minimum percentage."""
    rules = cache.get("srms_grading_rules")
    if rules is None:
        rules = list(GradingRule.objects.order_by("-min_percentage"))
        if not rules:
            ensure_default_grading_rules()
            rules = list(GradingRule.objects.order_by("-min_percentage"))
        cache.set("srms_grading_rules", rules, timeout=300)
    return rules


def evaluate_percentage(percentage: Decimal, rules: list[GradingRule] | None = None) -> tuple[str, bool]:
    """Resolve grade letter and passing status from configured GradingRule records."""
    rules = rules if rules is not None else get_cached_grading_rules()

    for rule in rules:
        if rule.min_percentage <= percentage <= rule.max_percentage:
            return rule.grade, rule.is_passing

    sys_setting = SystemSetting.get_cached()
    pass_pct = sys_setting.pass_percentage if sys_setting else Decimal("40.00")
    if percentage >= pass_pct:
        return "P", True
    return "F", False


def compute_marks_grade_and_status(marks_obj: Marks, rules: list[GradingRule] | None = None) -> tuple[str, str]:
    """Compute subject grade and Pass/Fail status for a Marks entry."""
    if marks_obj.result_status == Marks.ResultStatus.ABSENT:
        return "AB", Marks.ResultStatus.FAIL
    pct = (Decimal(marks_obj.marks_obtained) / Decimal(marks_obj.max_marks)) * Decimal("100")
    pct = pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    grade, is_pass = evaluate_percentage(pct, rules=rules)
    status = Marks.ResultStatus.PASS if is_pass else Marks.ResultStatus.FAIL
    return grade, status


@transaction.atomic
def recompute_student_exam_result(
    examination: Examination,
    student,
    marks_entries: list[Marks] | None = None,
    rules: list[GradingRule] | None = None,
) -> Result:
    """Aggregate subject marks into an overall Result record for a student."""
    if marks_entries is None:
        marks_entries = list(Marks.objects.filter(examination=examination, student=student))

    total_max = sum((m.max_marks for m in marks_entries), Decimal("0.00"))
    total_obtained = sum((m.marks_obtained for m in marks_entries), Decimal("0.00"))

    if total_max > 0:
        pct = ((total_obtained / total_max) * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    else:
        pct = Decimal("0.00")

    overall_grade, _ = evaluate_percentage(pct, rules=rules)
    has_failure = any(
        m.result_status in (Marks.ResultStatus.FAIL, Marks.ResultStatus.ABSENT)
        for m in marks_entries
    )
    overall_status = (
        Result.ResultStatus.FAIL
        if (has_failure or not marks_entries)
        else Result.ResultStatus.PASS
    )

    result_obj, _ = Result.objects.update_or_create(
        examination=examination,
        student=student,
        defaults={
            "total_max_marks": total_max,
            "total_marks_obtained": total_obtained,
            "percentage": pct,
            "overall_grade": overall_grade if overall_status == Result.ResultStatus.PASS else "F",
            "result_status": overall_status,
            "is_published": examination.is_published,
            "published_at": examination.published_at,
        },
    )
    return result_obj


@transaction.atomic
def publish_examination_results(examination: Examination, actor=None, request=None) -> int:
    """Recalculate all results for an examination and publish them to students."""
    now = timezone.now()
    examination.is_published = True
    examination.published_at = now
    examination.published_by = actor
    examination.save(update_fields=["is_published", "published_at", "published_by", "updated_at"])

    marks_by_student: dict[int, list[Marks]] = defaultdict(list)
    for mark in Marks.objects.filter(examination=examination):
        marks_by_student[mark.student_id].append(mark)

    from apps.students.models import Student

    rules = get_cached_grading_rules()
    students = Student.objects.filter(pk__in=marks_by_student.keys())
    count = 0
    for student in students:
        recompute_student_exam_result(
            examination,
            student,
            marks_entries=marks_by_student[student.pk],
            rules=rules,
        )
        count += 1

    log_audit_event(
        action=AuditLog.Action.PUBLISH,
        model_name="Examination",
        object_id=str(examination.pk),
        object_repr=f"Published results for {examination} ({count} students)",
        actor=actor,
        request=request,
    )
    return count
