from django.contrib import admin

from apps.curriculum.models import Curriculum, Subject


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "primary_department", "academic_level", "default_credits", "subject_type", "is_active")
    list_filter = ("primary_department", "academic_level", "subject_type", "is_active")
    search_fields = ("code", "name")


@admin.register(Curriculum)
class CurriculumAdmin(admin.ModelAdmin):
    list_display = ("programme", "subject", "academic_year", "semester_number", "credits", "subject_type", "is_active")
    list_filter = ("academic_year", "programme", "semester_number", "subject_type", "is_active")
    search_fields = ("subject__code", "subject__name", "programme__name")
