from django.core.exceptions import ValidationError
from django.db import models

from apps.departments.models import Department


class Programme(models.Model):
    """Undergraduate (UG) or Postgraduate (PG) academic programme."""

    class AcademicLevel(models.TextChoices):
        UG = "UG", "Undergraduate (UG)"
        PG = "PG", "Postgraduate (PG)"

    code = models.CharField(max_length=25, unique=True, db_index=True)
    name = models.CharField(max_length=150, unique=True)
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="programmes",
    )
    academic_level = models.CharField(
        max_length=5,
        choices=AcademicLevel.choices,
        default=AcademicLevel.UG,
        db_index=True,
    )
    duration_years = models.PositiveSmallIntegerField(default=3)
    total_semesters = models.PositiveSmallIntegerField(default=6)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_deleted = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["academic_level", "name"]
        indexes = [
            models.Index(fields=["department", "academic_level"]),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.academic_level})"

    def clean(self) -> None:
        super().clean()
        if self.duration_years < 1:
            raise ValidationError({"duration_years": "Duration years must be at least 1."})
        if self.total_semesters < 1:
            raise ValidationError({"total_semesters": "Total semesters must be at least 1."})

    def semester_range(self):
        return range(1, self.total_semesters + 1)
