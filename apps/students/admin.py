from django.contrib import admin

from apps.students.models import Guardian, Student, StudentEnrollment, SubjectEnrollment


class GuardianInline(admin.StackedInline):
    model = Guardian
    extra = 0


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = (
        "register_number",
        "full_name",
        "department",
        "programme",
        "academic_level",
        "current_semester",
        "student_status",
    )
    list_filter = ("academic_level", "department", "programme", "student_status", "is_deleted")
    search_fields = ("register_number", "student_id", "first_name", "last_name", "email")
    inlines = [GuardianInline]


@admin.register(StudentEnrollment)
class StudentEnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "programme", "academic_year", "semester_number", "status")
    list_filter = ("academic_year", "programme", "semester_number", "status")


@admin.register(SubjectEnrollment)
class SubjectEnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "curriculum", "status")
    list_filter = ("status",)
