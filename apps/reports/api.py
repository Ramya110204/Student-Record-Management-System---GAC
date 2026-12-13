"""Django REST Framework serializers and read/analytics API views."""

from rest_framework import serializers, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import IsStaffMember
from apps.curriculum.models import Subject
from apps.departments.models import Department
from apps.programmes.models import Programme
from apps.reports.services import get_dashboard_analytics
from apps.students.models import Student
from apps.students.services import get_scoped_students_queryset


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "code", "name", "short_name", "is_active"]


class ProgrammeSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = Programme
        fields = [
            "id",
            "code",
            "name",
            "department",
            "department_name",
            "academic_level",
            "duration_years",
            "total_semesters",
            "is_active",
        ]


class SubjectSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="primary_department.name", read_only=True)

    class Meta:
        model = Subject
        fields = [
            "id",
            "code",
            "name",
            "primary_department",
            "department_name",
            "academic_level",
            "default_credits",
            "subject_type",
            "is_active",
        ]


class StudentSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    programme_name = serializers.CharField(source="programme.name", read_only=True)
    academic_year_name = serializers.CharField(source="academic_year.name", read_only=True)

    class Meta:
        model = Student
        fields = [
            "id",
            "student_id",
            "register_number",
            "first_name",
            "last_name",
            "email",
            "mobile_number",
            "academic_level",
            "department",
            "department_name",
            "programme",
            "programme_name",
            "academic_year",
            "academic_year_name",
            "current_semester",
            "student_status",
        ]


class DepartmentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Department.objects.filter(is_deleted=False, is_active=True).order_by("name")
    serializer_class = DepartmentSerializer
    permission_classes = [IsAuthenticated]
    search_fields = ["code", "name"]


class ProgrammeViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Programme.objects.filter(is_deleted=False, is_active=True).select_related("department")
    serializer_class = ProgrammeSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["department", "academic_level"]
    search_fields = ["code", "name"]


class SubjectViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Subject.objects.filter(is_deleted=False, is_active=True).select_related(
        "primary_department"
    )
    serializer_class = SubjectSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["primary_department", "academic_level", "subject_type"]
    search_fields = ["code", "name"]


class StudentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = StudentSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = [
        "department",
        "programme",
        "academic_level",
        "academic_year",
        "current_semester",
        "student_status",
    ]
    search_fields = ["register_number", "student_id", "first_name", "last_name", "email"]

    def get_queryset(self):
        return get_scoped_students_queryset(self.request.user)


@api_view(["GET"])
@permission_classes([IsStaffMember])
def dashboard_stats_api(request):
    """Return live dashboard KPI cards and chart datasets as JSON."""
    return Response(get_dashboard_analytics(request.user))
