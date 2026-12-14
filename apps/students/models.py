import os
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from apps.academics.models import AcademicYear, Semester
from apps.curriculum.models import Curriculum
from apps.departments.models import Department
from apps.programmes.models import Programme


def validate_profile_photo(image):
    """Ensure uploaded student photos are safe image formats under 2 MB."""
    if not image:
        return
    max_size = 2 * 1024 * 1024
    if image.size > max_size:
        raise ValidationError("Profile photo file size must not exceed 2 MB.")
    ext = os.path.splitext(image.name)[1].lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        raise ValidationError("Allowed photo formats: JPG, JPEG, PNG, WEBP.")


class Student(models.Model):
    """Core student personal and academic record."""

    class Gender(models.TextChoices):
        MALE = "MALE", "Male"
        FEMALE = "FEMALE", "Female"
        OTHER = "OTHER", "Other"

    class BloodGroup(models.TextChoices):
        A_POS = "A+", "A+"
        A_NEG = "A-", "A-"
        B_POS = "B+", "B+"
        B_NEG = "B-", "B-"
        AB_POS = "AB+", "AB+"
        AB_NEG = "AB-", "AB-"
        O_POS = "O+", "O+"
        O_NEG = "O-", "O-"

    class AdmissionType(models.TextChoices):
        REGULAR = "REGULAR", "Regular"
        LATERAL = "LATERAL", "Lateral Entry"
        TRANSFER = "TRANSFER", "Transfer"

    class StudyStatus(models.TextChoices):
        FULL_TIME = "FULL_TIME", "Full Time"
        PART_TIME = "PART_TIME", "Part Time"

    class StudentStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        GRADUATED = "GRADUATED", "Graduated"
        DISCONTINUED = "DISCONTINUED", "Discontinued"
        SUSPENDED = "SUSPENDED", "Suspended"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="student_profile",
    )
    student_id = models.CharField(max_length=30, unique=True, db_index=True)
    register_number = models.CharField(max_length=30, unique=True, db_index=True)
    first_name = models.CharField(max_length=80, db_index=True)
    last_name = models.CharField(max_length=80, db_index=True)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=10, choices=Gender.choices)
    email = models.EmailField(unique=True, db_index=True)
    mobile_number = models.CharField(max_length=20)
    profile_photo = models.ImageField(
        upload_to="student_photos/",
        null=True,
        blank=True,
        validators=[validate_profile_photo],
    )
    blood_group = models.CharField(
        max_length=5,
        choices=BloodGroup.choices,
        blank=True,
    )
    address = models.TextField()
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80)
    pin_code = models.CharField(max_length=12)

    # Academic details (normalized via ForeignKeys)
    admission_number = models.CharField(max_length=30, unique=True, db_index=True)
    admission_date = models.DateField()
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name="students",
    )
    academic_level = models.CharField(
        max_length=5,
        choices=Programme.AcademicLevel.choices,
        db_index=True,
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="students",
    )
    programme = models.ForeignKey(
        Programme,
        on_delete=models.PROTECT,
        related_name="students",
    )
    current_semester = models.PositiveSmallIntegerField(default=1, db_index=True)
    admission_type = models.CharField(
        max_length=15,
        choices=AdmissionType.choices,
        default=AdmissionType.REGULAR,
    )
    study_status = models.CharField(
        max_length=15,
        choices=StudyStatus.choices,
        default=StudyStatus.FULL_TIME,
    )
    student_status = models.CharField(
        max_length=15,
        choices=StudentStatus.choices,
        default=StudentStatus.ACTIVE,
        db_index=True,
    )
    graduation_year = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Optional override for completion year (defaults to admission year + programme duration).",
    )
    is_deleted = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["register_number", "first_name"]
        indexes = [
            models.Index(fields=["first_name", "last_name"]),
            models.Index(fields=["department", "programme", "student_status"]),
            models.Index(fields=["academic_level", "student_status"]),
        ]

    def __str__(self) -> str:
        return f"{self.register_number} - {self.full_name}"

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def batch_start_year(self) -> int:
        if self.academic_year_id and self.academic_year.name[:4].isdigit():
            return int(self.academic_year.name[:4])
        if self.admission_date:
            return self.admission_date.year
        return timezone.localdate().year

    @property
    def effective_graduation_year(self) -> int:
        if self.graduation_year:
            return self.graduation_year
        duration = self.programme.duration_years if self.programme_id else 3
        return self.batch_start_year + duration

    @property
    def graduation_batch(self) -> str:
        return f"{self.batch_start_year}-{self.effective_graduation_year}"

    def clean(self) -> None:
        super().clean()
        if self.programme_id and self.department_id:
            if self.programme.department_id != self.department_id:
                raise ValidationError(
                    {"programme": "Selected programme does not belong to the chosen department."}
                )
        if self.programme_id and self.academic_level:
            if self.programme.academic_level != self.academic_level:
                raise ValidationError(
                    {"academic_level": "Academic level must match the selected programme's level (UG/PG)."}
                )
        if self.programme_id and (
            self.current_semester < 1 or self.current_semester > self.programme.total_semesters
        ):
            raise ValidationError(
                {
                    "current_semester": (
                        f"Current semester must be between 1 and {self.programme.total_semesters}."
                    )
                }
            )


class Guardian(models.Model):
    """Parent or guardian contact record for a student."""

    class Relationship(models.TextChoices):
        FATHER = "FATHER", "Father"
        MOTHER = "MOTHER", "Mother"
        GUARDIAN = "GUARDIAN", "Legal Guardian"
        OTHER = "OTHER", "Other"

    student = models.OneToOneField(
        Student,
        on_delete=models.CASCADE,
        related_name="guardian",
    )
    guardian_name = models.CharField(max_length=150)
    relationship = models.CharField(
        max_length=20,
        choices=Relationship.choices,
        default=Relationship.FATHER,
    )
    mobile_number = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    address = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.guardian_name} ({self.get_relationship_display()}) - {self.student.register_number}"


class StudentEnrollment(models.Model):
    """Tracks semester-by-semester enrolment and academic progression history."""

    class Status(models.TextChoices):
        ENROLLED = "ENROLLED", "Enrolled"
        PROMOTED = "PROMOTED", "Promoted"
        COMPLETED = "COMPLETED", "Completed"
        DETAINED = "DETAINED", "Detained"
        DROPPED = "DROPPED", "Dropped"

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="enrollments",
    )
    programme = models.ForeignKey(
        Programme,
        on_delete=models.PROTECT,
        related_name="student_enrollments",
    )
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.PROTECT,
        related_name="student_enrollments",
    )
    semester_number = models.PositiveSmallIntegerField()
    semester = models.ForeignKey(
        Semester,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="student_enrollments",
    )
    enrollment_date = models.DateField(default=timezone.localdate)
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.ENROLLED,
        db_index=True,
    )
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-academic_year__start_date", "-semester_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["student", "programme", "academic_year", "semester_number"],
                name="uniq_student_prog_year_sem_enroll",
            )
        ]

    def __str__(self) -> str:
        return f"{self.student.register_number} | {self.programme.code} | Sem {self.semester_number} ({self.academic_year.name})"


class SubjectEnrollment(models.Model):
    """Links a student's semester enrolment to specific curriculum subjects."""

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"
        DROPPED = "DROPPED", "Dropped"

    student_enrollment = models.ForeignKey(
        StudentEnrollment,
        on_delete=models.CASCADE,
        related_name="subject_enrollments",
    )
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="subject_enrollments",
    )
    curriculum = models.ForeignKey(
        Curriculum,
        on_delete=models.PROTECT,
        related_name="student_enrollments",
    )
    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["curriculum__semester_number", "curriculum__subject__code"]
        constraints = [
            models.UniqueConstraint(
                fields=["student_enrollment", "curriculum"],
                name="uniq_subj_enroll_per_sem",
            )
        ]

    def __str__(self) -> str:
        return f"{self.student.register_number} -> {self.curriculum.subject.code}"
