from decimal import Decimal
from django.contrib.auth.models import AbstractUser, Group
from django.core.cache import cache
from django.db import models


class User(AbstractUser):
    """Custom user model supporting role-based access control for SRMS."""

    class Role(models.TextChoices):
        SUPER_ADMIN = "SUPER_ADMIN", "Super Administrator"
        COLLEGE_ADMIN = "COLLEGE_ADMIN", "College Administrator"
        DEPARTMENT_HEAD = "DEPARTMENT_HEAD", "Department Head"
        FACULTY = "FACULTY", "Faculty"
        STUDENT = "STUDENT", "Student"

    email = models.EmailField(unique=True, db_index=True)
    role = models.CharField(
        max_length=25,
        choices=Role.choices,
        default=Role.STUDENT,
        db_index=True,
    )
    phone = models.CharField(max_length=20, blank=True)
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
        help_text="Assigned department for Department Heads or department-scoped staff.",
    )
    must_change_password = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["username"]
        indexes = [
            models.Index(fields=["role", "is_active"]),
        ]

    def __str__(self) -> str:
        full = self.get_full_name().strip()
        return f"{full or self.username} ({self.get_role_display()})"

    @property
    def is_super_admin(self) -> bool:
        return self.is_superuser or self.role == self.Role.SUPER_ADMIN

    @property
    def is_college_admin(self) -> bool:
        return self.role == self.Role.COLLEGE_ADMIN

    @property
    def is_department_head(self) -> bool:
        return self.role == self.Role.DEPARTMENT_HEAD

    @property
    def is_faculty(self) -> bool:
        return self.role == self.Role.FACULTY

    @property
    def is_student(self) -> bool:
        return self.role == self.Role.STUDENT

    @property
    def is_admin_level(self) -> bool:
        return self.is_super_admin or self.is_college_admin

    def sync_role_group(self) -> None:
        """Ensure the user belongs to the Django Group corresponding to their role."""
        if not self.pk:
            return
        group_name = self.get_role_display()
        group, _ = Group.objects.get_or_create(name=group_name)
        role_group_names = [label for _, label in self.Role.choices]
        existing_role_groups = self.groups.filter(name__in=role_group_names).exclude(pk=group.pk)
        if existing_role_groups.exists():
            self.groups.remove(*existing_role_groups)
        self.groups.add(group)


class SystemSetting(models.Model):
    """Institution-wide configurable academic and system settings."""

    institution_name = models.CharField(
        max_length=200,
        default="Government Arts and Science College",
    )
    institution_short_name = models.CharField(max_length=30, default="GASC SRMS")
    institution_email = models.EmailField(default="admin@college.edu")
    institution_phone = models.CharField(max_length=30, default="+91-000-0000000")
    institution_address = models.TextField(blank=True, default="College Campus, India")
    default_ug_duration_years = models.PositiveSmallIntegerField(default=3)
    default_ug_semesters = models.PositiveSmallIntegerField(default=6)
    default_pg_duration_years = models.PositiveSmallIntegerField(default=2)
    default_pg_semesters = models.PositiveSmallIntegerField(default=4)
    min_attendance_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("75.00"),
    )
    pass_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("40.00"),
    )
    register_number_prefix = models.CharField(max_length=15, default="REG")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "System Setting"
        verbose_name_plural = "System Settings"

    def __str__(self) -> str:
        return self.institution_name

    @classmethod
    def get_solo(cls) -> "SystemSetting":
        """Retrieve or create the singleton settings row."""
        obj, _ = cls.objects.get_or_create(pk=1)
        cache.set("srms_system_setting", obj, timeout=300)
        return obj

    @classmethod
    def get_cached(cls):
        """Return cached SystemSetting instance without redundant DB hits per request."""
        cached = cache.get("srms_system_setting")
        if cached is False:
            return None
        if cached is None:
            cached = cls.objects.first()
            cache.set("srms_system_setting", cached if cached is not None else False, timeout=300)
        return cached

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.set("srms_system_setting", self, timeout=300)

    def delete(self, *args, **kwargs):
        cache.delete("srms_system_setting")
        return super().delete(*args, **kwargs)
