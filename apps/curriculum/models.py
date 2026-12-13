from django.core.exceptions import ValidationError
from django.db import models

from apps.academics.models import AcademicYear, Semester
from apps.departments.models import Department
from apps.programmes.models import Programme


class SubjectType(models.TextChoices):
    CORE = "CORE", "Core"
    ELECTIVE = "ELECTIVE", "Elective"
    SKILL_BASED = "SKILL_BASED", "Skill-based"


class Subject(models.Model):
    """Master subject catalogue item allocatable across multiple programmes."""

    class LevelChoices(models.TextChoices):
        UG = "UG", "Undergraduate (UG)"
        PG = "PG", "Postgraduate (PG)"
        BOTH = "BOTH", "UG & PG"

    code = models.CharField(max_length=25, unique=True, db_index=True)
    name = models.CharField(max_length=180, db_index=True)
    primary_department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="subjects",
    )
    academic_level = models.CharField(
        max_length=6,
        choices=LevelChoices.choices,
        default=LevelChoices.UG,
        db_index=True,
    )
    default_credits = models.PositiveSmallIntegerField(default=4)
    subject_type = models.CharField(
        max_length=20,
        choices=SubjectType.choices,
        default=SubjectType.CORE,
        db_index=True,
    )
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_deleted = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code", "name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"

    def clean(self) -> None:
        super().clean()
        if self.default_credits < 1 or self.default_credits > 10:
            raise ValidationError({"default_credits": "Credits must be between 1 and 10."})


class Curriculum(models.Model):
    """Allocates a Subject to a Programme, Academic Year, and Semester."""

    programme = models.ForeignKey(
        Programme,
        on_delete=models.CASCADE,
        related_name="curriculum_items",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.PROTECT,
        related_name="curriculum_allocations",
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name="curriculum_items",
    )
    semester_number = models.PositiveSmallIntegerField(db_index=True)
    semester = models.ForeignKey(
        Semester,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="curriculum_items",
    )
    credits = models.PositiveSmallIntegerField(default=4)
    subject_type = models.CharField(
        max_length=20,
        choices=SubjectType.choices,
        default=SubjectType.CORE,
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["programme__name", "semester_number", "subject__code"]
        constraints = [
            models.UniqueConstraint(
                fields=["programme", "subject", "academic_year", "semester_number"],
                name="uniq_curriculum_prog_subj_year_sem",
            )
        ]
        indexes = [
            models.Index(fields=["programme", "academic_year", "semester_number"]),
        ]

    def __str__(self) -> str:
        return f"{self.programme.code} | Sem {self.semester_number} | {self.subject.code} ({self.academic_year.name})"

    @property
    def department(self):
        return self.programme.department

    @property
    def academic_level(self):
        return self.programme.academic_level

    def clean(self) -> None:
        super().clean()
        if self.programme_id and (
            self.semester_number < 1 or self.semester_number > self.programme.total_semesters
        ):
            raise ValidationError(
                {
                    "semester_number": (
                        f"Semester number must be between 1 and {self.programme.total_semesters} "
                        f"for {self.programme.name}."
                    )
                }
            )
        if self.credits < 1 or self.credits > 10:
            raise ValidationError({"credits": "Credit value must be between 1 and 10."})
