from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm

from apps.accounts.models import SystemSetting, User


class SRMSLoginForm(AuthenticationForm):
    """Styled authentication form with optional portal context and Remember Me."""

    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "class": "form-control srms-glass-input",
                "placeholder": "Username / Register Number",
                "autocomplete": "username",
                "autocorrect": "off",
                "autocapitalize": "none",
                "spellcheck": "false",
                "autofocus": True,
            }
        ),
    )
    password = forms.CharField(
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control srms-glass-input",
                "placeholder": "Password",
                "autocomplete": "current-password",
            }
        ),
    )
    remember_me = forms.BooleanField(
        required=False,
        initial=True,
        label="Remember Me",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input srms-glass-check"}),
    )


class UserCreateForm(UserCreationForm):
    """Form for creating SRMS users with role and department assignment."""

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "phone",
            "role",
            "department",
            "is_active",
        ]
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-control"}),
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "role": forms.Select(attrs={"class": "form-select"}),
            "department": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].widget.attrs["class"] = "form-control"
        self.fields["password2"].widget.attrs["class"] = "form-control"
        self.fields["first_name"].required = True
        self.fields["email"].required = True

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        department = cleaned.get("department")
        if role == User.Role.DEPARTMENT_HEAD and not department:
            self.add_error("department", "Department is required for a Department Head.")
        return cleaned


class UserUpdateForm(forms.ModelForm):
    """Form for updating an existing SRMS user account."""

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "phone",
            "role",
            "department",
            "is_active",
        ]
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-control"}),
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "role": forms.Select(attrs={"class": "form-select"}),
            "department": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        department = cleaned.get("department")
        if role == User.Role.DEPARTMENT_HEAD and not department:
            self.add_error("department", "Department is required for a Department Head.")
        return cleaned


class SRMSPasswordChangeForm(PasswordChangeForm):
    """Bootstrap-styled password change form."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"


class AdminResetPasswordForm(forms.Form):
    """Form allowing Super Administrators to reset a user's password."""

    new_password1 = forms.CharField(
        label="New Password",
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
        min_length=8,
    )
    new_password2 = forms.CharField(
        label="Confirm New Password",
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
        min_length=8,
    )

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get("new_password1")
        p2 = cleaned.get("new_password2")
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError("The two password fields must match.")
        return cleaned


class SystemSettingForm(forms.ModelForm):
    """Form for configuring institutional and academic defaults."""

    class Meta:
        model = SystemSetting
        fields = [
            "institution_name",
            "institution_short_name",
            "institution_email",
            "institution_phone",
            "institution_address",
            "default_ug_duration_years",
            "default_ug_semesters",
            "default_pg_duration_years",
            "default_pg_semesters",
            "min_attendance_percentage",
            "pass_percentage",
            "register_number_prefix",
        ]
        widgets = {
            "institution_name": forms.TextInput(attrs={"class": "form-control"}),
            "institution_short_name": forms.TextInput(attrs={"class": "form-control"}),
            "institution_email": forms.EmailInput(attrs={"class": "form-control"}),
            "institution_phone": forms.TextInput(attrs={"class": "form-control"}),
            "institution_address": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "default_ug_duration_years": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "default_ug_semesters": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "default_pg_duration_years": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "default_pg_semesters": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "min_attendance_percentage": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": 0, "max": 100}
            ),
            "pass_percentage": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": 0, "max": 100}
            ),
            "register_number_prefix": forms.TextInput(attrs={"class": "form-control"}),
        }
