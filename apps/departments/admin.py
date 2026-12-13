from django.contrib import admin

from apps.departments.models import Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "short_name", "head", "is_active", "is_deleted")
    list_filter = ("is_active", "is_deleted")
    search_fields = ("code", "name", "short_name")
