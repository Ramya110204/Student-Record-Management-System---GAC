from django import forms

from apps.accounts.models import User
from apps.departments.models import Department


class DepartmentForm(forms.ModelForm):
    """Form for creating and editing academic departments."""

    class Meta:
        model = Department
        fields = ["code", "name", "short_name", "head", "description", "is_active"]
        widgets = {
            "code": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. CS"}),
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Department of Computer Science"}
            ),
            "short_name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Computer Science"}
            ),
            "head": forms.Select(attrs={"class": "form-select"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["head"].queryset = User.objects.filter(
            role=User.Role.DEPARTMENT_HEAD, is_active=True
        ).order_by("first_name", "username")
        self.fields["head"].required = False

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()
