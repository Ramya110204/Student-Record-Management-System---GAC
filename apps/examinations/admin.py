from django.contrib import admin

from apps.examinations.models import Examination, GradingRule, Marks, Result


@admin.register(GradingRule)
class GradingRuleAdmin(admin.ModelAdmin):
    list_display = ("grade", "min_percentage", "max_percentage", "grade_point", "is_passing")


@admin.register(Examination)
class ExaminationAdmin(admin.ModelAdmin):
    list_display = ("name", "exam_type", "programme", "academic_year", "semester_number", "is_published")
    list_filter = ("exam_type", "academic_year", "is_published")


@admin.register(Marks)
class MarksAdmin(admin.ModelAdmin):
    list_display = ("examination", "student", "subject", "marks_obtained", "max_marks", "grade", "result_status")
    list_filter = ("result_status", "examination")


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display = ("examination", "student", "total_marks_obtained", "percentage", "overall_grade", "result_status", "is_published")
    list_filter = ("result_status", "is_published")
