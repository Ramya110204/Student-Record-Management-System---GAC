from django.contrib import admin

from apps.academics.models import AcademicYear, Semester


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ("name", "start_date", "end_date", "is_current", "is_active")
    list_filter = ("is_current", "is_active")


@admin.register(Semester)
class SemesterAdmin(admin.ModelAdmin):
    list_display = ("name", "academic_year", "semester_number", "academic_level", "is_current", "is_active")
    list_filter = ("academic_year", "academic_level", "is_current", "is_active")
