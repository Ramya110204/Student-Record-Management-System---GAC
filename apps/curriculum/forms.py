from django import forms

from apps.academics.models import AcademicYear, Semester
from apps.curriculum.models import Curriculum, Subject
from apps.departments.models import Department
from apps.programmes.models import Programme


class SubjectForm(forms.ModelForm):
    """Form for managing master subject catalogue entries."""

    class Meta:
        model = Subject
        fields = [
            "code",
            "name",
            "primary_department",
            "academic_level",
            "default_credits",
            "subject_type",
            "description",
            "is_active",
        ]
        widgets = {
            "code": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. CSC301"}),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "primary_department": forms.Select(attrs={"class": "form-select"}),
            "academic_level": forms.Select(attrs={"class": "form-select"}),
            "default_credits": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 10}),
            "subject_type": forms.Select(attrs={"class": "form-select"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        dept_qs = Department.objects.filter(is_deleted=False, is_active=True).order_by("name")
        if user and user.is_department_head and user.department_id:
            dept_qs = dept_qs.filter(pk=user.department_id)
        self.fields["primary_department"].queryset = dept_qs

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()


class CurriculumForm(forms.ModelForm):
    """Form for allocating subjects to programmes, academic years, and semesters."""

    class Meta:
        model = Curriculum
        fields = [
            "programme",
            "subject",
            "academic_year",
            "semester_number",
            "semester",
            "credits",
            "subject_type",
            "is_active",
        ]
        widgets = {
            "programme": forms.Select(attrs={"class": "form-select"}),
            "subject": forms.Select(attrs={"class": "form-select"}),
            "academic_year": forms.Select(attrs={"class": "form-select"}),
            "semester_number": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 12}),
            "semester": forms.Select(attrs={"class": "form-select"}),
            "credits": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 10}),
            "subject_type": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        prog_qs = Programme.objects.filter(is_deleted=False, is_active=True).select_related("department")
        if user and user.is_department_head and user.department_id:
            prog_qs = prog_qs.filter(department_id=user.department_id)
        self.fields["programme"].queryset = prog_qs.order_by("academic_level", "name")
        self.fields["subject"].queryset = Subject.objects.filter(
            is_deleted=False, is_active=True
        ).order_by("code")
        self.fields["academic_year"].queryset = AcademicYear.objects.filter(is_active=True)
        self.fields["semester"].queryset = Semester.objects.filter(is_active=True).select_related(
            "academic_year"
        )
        self.fields["semester"].required = False
