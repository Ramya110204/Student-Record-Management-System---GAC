from django import forms

from apps.academics.models import AcademicYear, Semester


class AcademicYearForm(forms.ModelForm):
    """Form for creating and editing academic years."""

    class Meta:
        model = AcademicYear
        fields = ["name", "start_date", "end_date", "is_current", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. 2025-2026"}),
            "start_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "end_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "is_current": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class SemesterForm(forms.ModelForm):
    """Form for creating and editing semesters."""

    class Meta:
        model = Semester
        fields = [
            "academic_year",
            "semester_number",
            "name",
            "academic_level",
            "start_date",
            "end_date",
            "is_current",
            "is_active",
        ]
        widgets = {
            "academic_year": forms.Select(attrs={"class": "form-select"}),
            "semester_number": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 12}),
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Semester I"}),
            "academic_level": forms.Select(attrs={"class": "form-select"}),
            "start_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "end_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "is_current": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
