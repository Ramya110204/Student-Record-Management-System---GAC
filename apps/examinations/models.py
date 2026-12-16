from decimal import Decimal
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import models

from apps.academics.models import AcademicYear
from apps.curriculum.models import Curriculum, Subject
from apps.programmes.models import Programme
from apps.students.models import Student


class GradingRule(models.Model):
    """Configurable grading scale rule."""

    grade = models.CharField(max_length=5, unique=True)
    min_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    max_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    grade_point = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("0.00"))
    is_passing = models.BooleanField(default=True)
    description = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-min_percentage"]

    def __str__(self) -> str:
        return f"{self.grade} ({self.min_percentage}% - {self.max_percentage}%)"

    def clean(self) -> None:
        super().clean()
        if self.min_percentage < 0 or self.max_percentage > 100 or self.min_percentage > self.max_percentage:
            raise ValidationError("Percentage range must be valid between 0 and 100.")

    def save(self, *args, **kwargs):
        cache.delete("srms_grading_rules")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        cache.delete("srms_grading_rules")
        return super().delete(*args, **kwargs)


class Examination(models.Model):
    """Represents an Internal, Model, or Semester examination for a programme & semester."""

    class ExamType(models.TextChoices):
        INTERNAL = "INTERNAL", "Internal Examination"
        MODEL = "MODEL", "Model Examination"
        SEMESTER = "SEMESTER", "Semester Examination"

    name = models.CharField(max_length=150)
    exam_type = models.CharField(
        max_length=15,
        choices=ExamType.choices,
        default=ExamType.SEMESTER,
        db_index=True,
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name="examinations",
    )
    programme = models.ForeignKey(
        Programme,
        on_delete=models.PROTECT,
        related_name="examinations",
    )
    semester_number = models.PositiveSmallIntegerField(db_index=True)
    exam_date = models.DateField(null=True, blank=True)
    is_published = models.BooleanField(default=False, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="published_examinations",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-academic_year__start_date", "programme__name", "semester_number", "-exam_date"]

    def __str__(self) -> str:
        return f"{self.name} | {self.programme.code} Sem {self.semester_number} ({self.academic_year.name})"

    def clean(self) -> None:
        super().clean()
        if self.programme_id and (
            self.semester_number < 1 or self.semester_number > self.programme.total_semesters
        ):
            raise ValidationError(
                {
                    "semester_number": (
                        f"Semester must be between 1 and {self.programme.total_semesters}."
                    )
                }
            )


class Marks(models.Model):
    """Subject-wise marks for a student in an examination."""

    class ResultStatus(models.TextChoices):
        PASS = "PASS", "Pass"
        FAIL = "FAIL", "Fail"
        ABSENT = "ABSENT", "Absent"

    examination = models.ForeignKey(
        Examination,
        on_delete=models.CASCADE,
        related_name="marks_entries",
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="marks",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.PROTECT,
        related_name="marks",
    )
    curriculum = models.ForeignKey(
        Curriculum,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="marks",
    )
    max_marks = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal("100.00"))
    marks_obtained = models.DecimalField(max_digits=6, decimal_places=2)
    grade = models.CharField(max_length=5, blank=True)
    result_status = models.CharField(
        max_length=10,
        choices=ResultStatus.choices,
        default=ResultStatus.PASS,
        db_index=True,
    )
    entered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="entered_marks",
    )
    remarks = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["examination", "student__register_number", "subject__code"]
        verbose_name_plural = "Marks"
        constraints = [
            models.UniqueConstraint(
                fields=["examination", "student", "subject"],
                name="uniq_marks_exam_student_subject",
            )
        ]

    def __str__(self) -> str:
        return f"{self.student.register_number} | {self.subject.code} | {self.marks_obtained}/{self.max_marks}"

    def clean(self) -> None:
        super().clean()
        if self.max_marks is None or self.max_marks <= 0:
            raise ValidationError({"max_marks": "Maximum marks must be greater than zero."})
        if self.marks_obtained is None or self.marks_obtained < 0:
            raise ValidationError({"marks_obtained": "Obtained marks cannot be negative."})
        if self.marks_obtained > self.max_marks:
            raise ValidationError(
                {"marks_obtained": "Obtained marks cannot exceed maximum marks."}
            )


class Result(models.Model):
    """Aggregated semester/examination result for a student."""

    class ResultStatus(models.TextChoices):
        PASS = "PASS", "Pass"
        FAIL = "FAIL", "Fail"

    examination = models.ForeignKey(
        Examination,
        on_delete=models.CASCADE,
        related_name="results",
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="results",
    )
    total_max_marks = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    total_marks_obtained = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0.00"))
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
    overall_grade = models.CharField(max_length=5, blank=True)
    result_status = models.CharField(
        max_length=10,
        choices=ResultStatus.choices,
        default=ResultStatus.PASS,
        db_index=True,
    )
    is_published = models.BooleanField(default=False, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-examination__semester_number", "student__register_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["examination", "student"],
                name="uniq_result_exam_student",
            )
        ]

    def __str__(self) -> str:
        return f"{self.student.register_number} | {self.examination.name} | {self.result_status}"
