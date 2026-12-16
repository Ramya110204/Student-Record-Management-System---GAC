import json
from django import forms
from django.db import transaction

from apps.accounts.models import User
from apps.academics.models import AcademicYear, Semester
from apps.departments.models import Department
from apps.programmes.models import Programme
from apps.students.models import Guardian, Student
from apps.students.services import generate_student_identifiers


class StudentForm(forms.ModelForm):
    """Form for creating and editing student personal and academic records."""

    create_user_account = forms.BooleanField(
        required=False,
        initial=True,
        label="Create Student Portal Login Account",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    portal_password = forms.CharField(
        required=False,
        label="Initial Portal Password",
        widget=forms.PasswordInput(attrs={"class": "form-control"}),
        help_text="Used only when creating a new student login (defaults to register number if left blank).",
    )

    class Meta:
        model = Student
        fields = [
            "student_id",
            "register_number",
            "first_name",
            "last_name",
            "date_of_birth",
            "gender",
            "email",
            "mobile_number",
            "profile_photo",
            "blood_group",
            "address",
            "city",
            "state",
            "pin_code",
            "admission_number",
            "admission_date",
            "academic_year",
            "academic_level",
            "department",
            "programme",
            "current_semester",
            "admission_type",
            "study_status",
            "student_status",
            "graduation_year",
        ]
        widgets = {
            "student_id": forms.TextInput(attrs={"class": "form-control", "placeholder": "Auto-generated if blank"}),
            "register_number": forms.TextInput(attrs={"class": "form-control", "placeholder": "Auto-generated if blank"}),
            "first_name": forms.TextInput(attrs={"class": "form-control"}),
            "last_name": forms.TextInput(attrs={"class": "form-control"}),
            "date_of_birth": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "gender": forms.Select(attrs={"class": "form-select"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "mobile_number": forms.TextInput(attrs={"class": "form-control"}),
            "profile_photo": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "blood_group": forms.Select(attrs={"class": "form-select"}),
            "address": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "city": forms.TextInput(attrs={"class": "form-control"}),
            "state": forms.TextInput(attrs={"class": "form-control"}),
            "pin_code": forms.TextInput(attrs={"class": "form-control"}),
            "admission_number": forms.TextInput(attrs={"class": "form-control", "placeholder": "Auto-generated if blank"}),
            "admission_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "academic_year": forms.Select(attrs={"class": "form-select"}),
            "academic_level": forms.Select(attrs={"class": "form-select"}),
            "department": forms.Select(attrs={"class": "form-select"}),
            "programme": forms.Select(attrs={"class": "form-select"}),
            "current_semester": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 12}),
            "admission_type": forms.Select(attrs={"class": "form-select"}),
            "study_status": forms.Select(attrs={"class": "form-select"}),
            "student_status": forms.Select(attrs={"class": "form-select"}),
            "graduation_year": forms.NumberInput(
                attrs={"class": "form-control", "min": 2000, "max": 2100, "placeholder": "Auto (e.g. 2025)"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student_id"].required = False
        self.fields["register_number"].required = False
        self.fields["admission_number"].required = False
        self.fields["department"].queryset = Department.objects.filter(
            is_deleted=False, is_active=True
        ).order_by("name")
        prog_qs = Programme.objects.filter(
            is_deleted=False, is_active=True
        ).select_related("department").order_by("academic_level", "name")
        self.fields["programme"].queryset = prog_qs
        programmes_meta = {
            str(p.pk): {"department_id": p.department_id, "academic_level": p.academic_level}
            for p in prog_qs
        }
        self.fields["programme"].widget.attrs["data-programmes-meta"] = json.dumps(programmes_meta)
        self.fields["academic_year"].queryset = AcademicYear.objects.filter(is_active=True)
        self.fields["current_semester"].min_value = 1
        self.fields["current_semester"].widget.attrs.update({"min": 1, "max": 12})

        if self.instance and self.instance.pk:
            self.fields["create_user_account"].initial = bool(self.instance.user_id)

    def clean(self):
        cleaned = super().clean()
        programme = cleaned.get("programme")
        academic_year = cleaned.get("academic_year")

        if programme and academic_year and (
            not cleaned.get("student_id")
            or not cleaned.get("register_number")
            or not cleaned.get("admission_number")
        ):
            generated = generate_student_identifiers(programme, academic_year)
            if not cleaned.get("student_id"):
                cleaned["student_id"] = generated["student_id"]
                self.instance.student_id = generated["student_id"]
            if not cleaned.get("register_number"):
                cleaned["register_number"] = generated["register_number"]
                self.instance.register_number = generated["register_number"]
            if not cleaned.get("admission_number"):
                cleaned["admission_number"] = generated["admission_number"]
                self.instance.admission_number = generated["admission_number"]
        return cleaned

    def save(self, commit=True):
        with transaction.atomic():
            student = super().save(commit=False)
            if self.cleaned_data.get("create_user_account") and not student.user_id:
                username = student.register_number.lower()
                if User.objects.filter(username=username).exists():
                    username = student.student_id.lower()
                if not User.objects.filter(email=student.email).exists():
                    raw_pw = self.cleaned_data.get("portal_password") or student.register_number
                    user = User.objects.create_user(
                        username=username,
                        email=student.email,
                        password=raw_pw,
                        first_name=student.first_name,
                        last_name=student.last_name,
                        role=User.Role.STUDENT,
                        department=student.department,
                        phone=student.mobile_number,
                    )
                    student.user = user
            if commit:
                student.save()
            return student


class GuardianForm(forms.ModelForm):
    """Form for parent or guardian contact details."""

    class Meta:
        model = Guardian
        fields = ["guardian_name", "relationship", "mobile_number", "email", "address"]
        widgets = {
            "guardian_name": forms.TextInput(attrs={"class": "form-control"}),
            "relationship": forms.Select(attrs={"class": "form-select"}),
            "mobile_number": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "address": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }


class EnrollmentForm(forms.Form):
    """Form to enroll a student in a semester and assign curriculum subjects."""

    student = forms.ModelChoiceField(
        queryset=Student.objects.filter(is_deleted=False, student_status=Student.StudentStatus.ACTIVE),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    academic_year = forms.ModelChoiceField(
        queryset=AcademicYear.objects.filter(is_active=True),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    semester_number = forms.IntegerField(
        min_value=1,
        max_value=12,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 12}),
    )
    semester = forms.ModelChoiceField(
        queryset=Semester.objects.filter(is_active=True),
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def clean(self):
        cleaned = super().clean()
        student = cleaned.get("student")
        sem_num = cleaned.get("semester_number")
        if student and sem_num and sem_num > student.programme.total_semesters:
            self.add_error(
                "semester_number",
                f"Semester cannot exceed {student.programme.total_semesters} for {student.programme.name}.",
            )
        return cleaned
