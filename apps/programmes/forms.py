from django import forms

from apps.accounts.models import SystemSetting
from apps.departments.models import Department
from apps.programmes.models import Programme


class ProgrammeForm(forms.ModelForm):
    """Form for creating and editing UG/PG programmes with configurable duration."""

    class Meta:
        model = Programme
        fields = [
            "code",
            "name",
            "department",
            "academic_level",
            "duration_years",
            "total_semesters",
            "description",
            "is_active",
        ]
        widgets = {
            "code": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. BSC-CS"}),
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. B.Sc. Computer Science"}),
            "department": forms.Select(attrs={"class": "form-select"}),
            "academic_level": forms.Select(attrs={"class": "form-select"}),
            "duration_years": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 10}),
            "total_semesters": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 20}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].queryset = Department.objects.filter(
            is_deleted=False, is_active=True
        ).order_by("name")
        if not self.instance.pk and not self.data:
            settings_obj = SystemSetting.objects.first()
            if settings_obj:
                self.fields["duration_years"].initial = settings_obj.default_ug_duration_years
                self.fields["total_semesters"].initial = settings_obj.default_ug_semesters

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()
