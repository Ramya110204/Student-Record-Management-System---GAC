from django import forms

from apps.academics.models import AcademicYear
from apps.examinations.models import Examination, GradingRule
from apps.programmes.models import Programme


class ExaminationForm(forms.ModelForm):
    """Form for creating and editing examinations."""

    class Meta:
        model = Examination
        fields = [
            "name",
            "exam_type",
            "academic_year",
            "programme",
            "semester_number",
            "exam_date",
            "is_active",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Semester I Examination"}),
            "exam_type": forms.Select(attrs={"class": "form-select"}),
            "academic_year": forms.Select(attrs={"class": "form-select"}),
            "programme": forms.Select(attrs={"class": "form-select"}),
            "semester_number": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 12}),
            "exam_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["academic_year"].queryset = AcademicYear.objects.filter(is_active=True)
        self.fields["programme"].queryset = Programme.objects.filter(
            is_deleted=False, is_active=True
        ).order_by("academic_level", "name")


class GradingRuleForm(forms.ModelForm):
    """Form for configuring grading rules."""

    class Meta:
        model = GradingRule
        fields = ["grade", "min_percentage", "max_percentage", "grade_point", "is_passing", "description"]
        widgets = {
            "grade": forms.TextInput(attrs={"class": "form-control"}),
            "min_percentage": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "max_percentage": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "grade_point": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "is_passing": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "description": forms.TextInput(attrs={"class": "form-control"}),
        }
