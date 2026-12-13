from django.conf import settings
from django.db import models

from apps.curriculum.models import Curriculum
from apps.departments.models import Department


class Faculty(models.Model):
    """Faculty profile linked to a user account and academic department."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="faculty_profile",
    )
    employee_id = models.CharField(max_length=30, unique=True, db_index=True)
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="faculty_members",
    )
    designation = models.CharField(max_length=100, default="Assistant Professor")
    qualification = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(unique=True, db_index=True)
    joining_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_deleted = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["user__first_name", "user__last_name", "employee_id"]
        verbose_name_plural = "Faculty"

    def __str__(self) -> str:
        full_name = self.user.get_full_name().strip() or self.user.username
        return f"{full_name} ({self.employee_id})"

    @property
    def full_name(self) -> str:
        return self.user.get_full_name().strip() or self.user.username


class FacultySubjectAssignment(models.Model):
    """Authorizes a faculty member to teach and manage a specific curriculum subject."""

    faculty = models.ForeignKey(
        Faculty,
        on_delete=models.CASCADE,
        related_name="subject_assignments",
    )
    curriculum = models.ForeignKey(
        Curriculum,
        on_delete=models.CASCADE,
        related_name="faculty_assignments",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["faculty__employee_id", "curriculum__programme__name", "curriculum__semester_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["faculty", "curriculum"],
                name="uniq_faculty_curriculum_assignment",
            )
        ]

    def __str__(self) -> str:
        return f"{self.faculty.full_name} -> {self.curriculum}"
