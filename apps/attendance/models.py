from django.conf import settings
from django.db import models

from apps.academics.models import AcademicYear
from apps.curriculum.models import Curriculum, Subject
from apps.students.models import Student


class Attendance(models.Model):
    """Daily subject-wise student attendance record."""

    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        ABSENT = "ABSENT", "Absent"
        ON_DUTY = "ON_DUTY", "On Duty"
        LEAVE = "LEAVE", "Leave"

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.PROTECT,
        related_name="attendance_records",
    )
    curriculum = models.ForeignKey(
        Curriculum,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="attendance_records",
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name="attendance_records",
    )
    semester_number = models.PositiveSmallIntegerField(db_index=True)
    date = models.DateField(db_index=True)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PRESENT,
        db_index=True,
    )
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="marked_attendances",
    )
    remarks = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "student__register_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "subject", "date"],
                name="uniq_attendance_student_subject_date",
            )
        ]
        indexes = [
            models.Index(fields=["subject", "date"]),
            models.Index(fields=["student", "semester_number"]),
        ]

    def __str__(self) -> str:
        return f"{self.student.register_number} | {self.subject.code} | {self.date} | {self.status}"
