from django import forms
from django.utils import timezone

from apps.attendance.models import Attendance
from apps.attendance.services import get_authorized_curricula_for_user


class AttendanceSessionForm(forms.Form):
    """Select curriculum subject and date to load student roster for attendance marking."""

    curriculum = forms.ModelChoiceField(
        queryset=None,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    date = forms.DateField(
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"class": "form-control", "type": "date"}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["curriculum"].queryset = get_authorized_curricula_for_user(user).order_by(
            "programme__name", "semester_number", "subject__code"
        )


class AttendanceCorrectionForm(forms.ModelForm):
    """Form for authorized correction of an existing attendance record."""

    class Meta:
        model = Attendance
        fields = ["status", "remarks"]
        widgets = {
            "status": forms.Select(attrs={"class": "form-select"}),
            "remarks": forms.TextInput(attrs={"class": "form-control"}),
        }
