from django import forms
from django.db import transaction

from apps.accounts.models import User
from apps.curriculum.models import Curriculum
from apps.departments.models import Department
from apps.faculty.models import Faculty, FacultySubjectAssignment


class FacultyForm(forms.ModelForm):
    """Form for creating or updating a Faculty member and their linked User account."""

    first_name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    last_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
        help_text="Required when creating a new faculty login. Leave blank on edit to keep existing password.",
    )

    class Meta:
        model = Faculty
        fields = [
            "employee_id",
            "department",
            "designation",
            "qualification",
            "phone",
            "email",
            "joining_date",
            "is_active",
        ]
        widgets = {
            "employee_id": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. FAC001"}),
            "department": forms.Select(attrs={"class": "form-select"}),
            "designation": forms.TextInput(attrs={"class": "form-control"}),
            "qualification": forms.TextInput(attrs={"class": "form-control"}),
            "phone": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "joining_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["department"].queryset = Department.objects.filter(
            is_deleted=False, is_active=True
        ).order_by("name")
        if self.instance and self.instance.pk and self.instance.user_id:
            self.fields["first_name"].initial = self.instance.user.first_name
            self.fields["last_name"].initial = self.instance.user.last_name
            self.fields["username"].initial = self.instance.user.username

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        qs = User.objects.filter(username=username)
        if self.instance and self.instance.pk and self.instance.user_id:
            qs = qs.exclude(pk=self.instance.user_id)
        if qs.exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        qs = User.objects.filter(email=email)
        if self.instance and self.instance.pk and self.instance.user_id:
            qs = qs.exclude(pk=self.instance.user_id)
        if qs.exists():
            raise forms.ValidationError("A user account with this email already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        if not self.instance.pk and not cleaned.get("password"):
            self.add_error("password", "Initial password is required when creating a faculty account.")
        return cleaned

    def save(self, commit=True):
        with transaction.atomic():
            if self.instance and self.instance.pk and self.instance.user_id:
                user = self.instance.user
                user.username = self.cleaned_data["username"]
                user.first_name = self.cleaned_data["first_name"]
                user.last_name = self.cleaned_data["last_name"]
                user.email = self.cleaned_data["email"]
                user.department = self.cleaned_data["department"]
                user.phone = self.cleaned_data.get("phone", "")
                user.is_active = self.cleaned_data.get("is_active", True)
                if self.cleaned_data.get("password"):
                    user.set_password(self.cleaned_data["password"])
                user.save()
            else:
                user = User.objects.create_user(
                    username=self.cleaned_data["username"],
                    email=self.cleaned_data["email"],
                    password=self.cleaned_data["password"],
                    first_name=self.cleaned_data["first_name"],
                    last_name=self.cleaned_data["last_name"],
                    role=User.Role.FACULTY,
                    department=self.cleaned_data["department"],
                    phone=self.cleaned_data.get("phone", ""),
                    is_active=self.cleaned_data.get("is_active", True),
                )

            faculty = super().save(commit=False)
            faculty.user = user
            if commit:
                faculty.save()
            return faculty


class FacultySubjectAssignmentForm(forms.ModelForm):
    """Form to assign a curriculum subject to a faculty member."""

    class Meta:
        model = FacultySubjectAssignment
        fields = ["faculty", "curriculum", "is_active"]
        widgets = {
            "faculty": forms.Select(attrs={"class": "form-select"}),
            "curriculum": forms.Select(attrs={"class": "form-select"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        faculty_qs = Faculty.objects.filter(is_deleted=False, is_active=True).select_related("user")
        curr_qs = Curriculum.objects.filter(is_active=True).select_related(
            "programme", "subject", "academic_year"
        )
        if user and user.is_department_head and user.department_id:
            faculty_qs = faculty_qs.filter(department_id=user.department_id)
            curr_qs = curr_qs.filter(programme__department_id=user.department_id)
        self.fields["faculty"].queryset = faculty_qs
        self.fields["curriculum"].queryset = curr_qs
