from django.core.exceptions import ValidationError
from django.db import models, transaction


class AcademicYear(models.Model):
    """Represents an institutional academic year (e.g., 2025-2026)."""

    name = models.CharField(max_length=30, unique=True, db_index=True)
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-start_date"]

    def __str__(self) -> str:
        return self.name

    def clean(self) -> None:
        super().clean()
        if self.start_date and self.end_date and self.end_date <= self.start_date:
            raise ValidationError({"end_date": "End date must be after start date."})

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.is_current:
                AcademicYear.objects.exclude(pk=self.pk).filter(is_current=True).update(
                    is_current=False
                )
            super().save(*args, **kwargs)


class Semester(models.Model):
    """Represents an academic semester within an AcademicYear."""

    class LevelScope(models.TextChoices):
        ALL = "ALL", "UG & PG"
        UG = "UG", "Undergraduate (UG)"
        PG = "PG", "Postgraduate (PG)"

    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name="semesters",
    )
    semester_number = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=60)
    academic_level = models.CharField(
        max_length=5,
        choices=LevelScope.choices,
        default=LevelScope.ALL,
        db_index=True,
    )
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    is_current = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-academic_year__start_date", "semester_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["academic_year", "semester_number", "academic_level"],
                name="uniq_semester_year_num_level",
            )
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.academic_year.name})"

    def clean(self) -> None:
        super().clean()
        if self.semester_number < 1:
            raise ValidationError({"semester_number": "Semester number must be at least 1."})
        if self.start_date and self.end_date and self.end_date <= self.start_date:
            raise ValidationError({"end_date": "End date must be after start date."})
