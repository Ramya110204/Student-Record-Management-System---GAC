from django.contrib import admin

from apps.programmes.models import Programme


@admin.register(Programme)
class ProgrammeAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "department", "academic_level", "duration_years", "total_semesters", "is_active")
    list_filter = ("academic_level", "department", "is_active", "is_deleted")
    search_fields = ("code", "name")
