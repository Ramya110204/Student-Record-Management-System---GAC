from django.conf import settings
from django.db import models


class Department(models.Model):
    """Academic department within the Arts and Science college."""

    code = models.CharField(max_length=20, unique=True, db_index=True)
    name = models.CharField(max_length=150, unique=True)
    short_name = models.CharField(max_length=80, blank=True)
    description = models.TextField(blank=True)
    head = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="headed_departments",
        limit_choices_to={"role": "DEPARTMENT_HEAD"},
    )
    is_active = models.BooleanField(default=True, db_index=True)
    is_deleted = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    @property
    def display_short_name(self) -> str:
        return self.short_name or self.name
