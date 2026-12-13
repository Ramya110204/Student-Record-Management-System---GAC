from django.contrib import admin

from apps.faculty.models import Faculty, FacultySubjectAssignment


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ("employee_id", "full_name", "department", "designation", "email", "is_active")
    list_filter = ("department", "is_active", "is_deleted")
    search_fields = ("employee_id", "user__first_name", "user__last_name", "email")


@admin.register(FacultySubjectAssignment)
class FacultySubjectAssignmentAdmin(admin.ModelAdmin):
    list_display = ("faculty", "curriculum", "is_active")
    list_filter = ("is_active", "curriculum__academic_year")
