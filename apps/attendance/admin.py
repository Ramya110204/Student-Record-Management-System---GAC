from django.contrib import admin

from apps.attendance.models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("date", "student", "subject", "semester_number", "status", "marked_by")
    list_filter = ("status", "semester_number", "date", "subject")
    search_fields = ("student__register_number", "student__first_name", "subject__code")
