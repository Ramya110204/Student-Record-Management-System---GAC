from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from apps.accounts.models import SystemSetting, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "role", "department", "is_active")
    list_filter = ("role", "is_active", "department")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("SRMS Role & Department", {"fields": ("role", "phone", "department", "must_change_password")}),
    )


@admin.register(SystemSetting)
class SystemSettingAdmin(admin.ModelAdmin):
    list_display = (
        "institution_name",
        "default_ug_semesters",
        "default_pg_semesters",
        "min_attendance_percentage",
        "pass_percentage",
    )
