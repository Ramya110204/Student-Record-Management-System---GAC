from datetime import date
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.academics.models import AcademicYear
from apps.curriculum.models import Curriculum, Subject, SubjectType
from apps.departments.models import Department
from apps.programmes.models import Programme


class AcademicsAndCurriculumTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_acad",
            email="admin_acad@college.edu",
            password="StrongPass!123",
            role=User.Role.COLLEGE_ADMIN,
        )
        self.client.force_login(self.admin)
        self.dept = Department.objects.create(
            code="DS", name="Department of Data Science", short_name="Data Science"
        )
        self.year = AcademicYear.objects.create(
            name="2025-2026",
            start_date=date(2025, 6, 1),
            end_date=date(2026, 5, 31),
            is_current=True,
        )

    def test_department_and_programme_crud(self):
        resp = self.client.post(
            reverse("departments:create"),
            {
                "code": "MAT",
                "name": "Department of Mathematics",
                "short_name": "Mathematics",
                "is_active": True,
            },
        )
        self.assertRedirects(resp, reverse("departments:list"))
        self.assertTrue(Department.objects.filter(code="MAT").exists())

        resp_prog = self.client.post(
            reverse("programmes:create"),
            {
                "code": "BSC-DS",
                "name": "B.Sc. Data Science",
                "department": self.dept.pk,
                "academic_level": Programme.AcademicLevel.UG,
                "duration_years": 3,
                "total_semesters": 6,
                "is_active": True,
            },
        )
        self.assertRedirects(resp_prog, reverse("programmes:list"))
        self.assertTrue(Programme.objects.filter(code="BSC-DS").exists())

    def test_subject_multi_programme_allocation_and_validation(self):
        ug_prog = Programme.objects.create(
            code="BSC-DS",
            name="B.Sc. Data Science",
            department=self.dept,
            academic_level=Programme.AcademicLevel.UG,
            duration_years=3,
            total_semesters=6,
        )
        pg_prog = Programme.objects.create(
            code="MSC-DS",
            name="M.Sc. Data Science",
            department=self.dept,
            academic_level=Programme.AcademicLevel.PG,
            duration_years=2,
            total_semesters=4,
        )
        subj = Subject.objects.create(
            code="DSC101",
            name="Python and R Programming for Data Science",
            primary_department=self.dept,
            academic_level=Subject.LevelChoices.BOTH,
            default_credits=4,
            subject_type=SubjectType.CORE,
        )
        Curriculum.objects.create(
            programme=ug_prog,
            subject=subj,
            academic_year=self.year,
            semester_number=1,
            credits=4,
        )
        Curriculum.objects.create(
            programme=pg_prog,
            subject=subj,
            academic_year=self.year,
            semester_number=1,
            credits=4,
        )
        self.assertEqual(subj.curriculum_allocations.count(), 2)

        invalid_curr = Curriculum(
            programme=pg_prog,
            subject=subj,
            academic_year=self.year,
            semester_number=6,  # PG only has 4 semesters
            credits=4,
        )
        with self.assertRaises(ValidationError):
            invalid_curr.full_clean()

    def test_academic_year_date_validation(self):
        bad_year = AcademicYear(
            name="InvalidYear",
            start_date=date(2026, 5, 1),
            end_date=date(2025, 5, 1),
        )
        with self.assertRaises(ValidationError):
            bad_year.full_clean()
