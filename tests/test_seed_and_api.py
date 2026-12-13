from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.curriculum.models import Subject
from apps.departments.models import Department
from apps.programmes.models import Programme


class SeedDataAndAPITests(TestCase):
    def test_seed_data_is_idempotent_and_accurate(self):
        call_command("seed_data")
        call_command("seed_data")  # Must not duplicate on second run

        self.assertEqual(Department.objects.filter(is_deleted=False).count(), 8)
        self.assertEqual(
            Programme.objects.filter(is_deleted=False, academic_level=Programme.AcademicLevel.UG).count(),
            10,
        )
        self.assertEqual(
            Programme.objects.filter(is_deleted=False, academic_level=Programme.AcademicLevel.PG).count(),
            10,
        )
        self.assertEqual(Subject.objects.filter(is_deleted=False).count(), 13)
        self.assertTrue(Subject.objects.filter(name="Metaverse").exists())
        self.assertTrue(Subject.objects.filter(name="Biometrics").exists())

    def test_drf_api_endpoints(self):
        call_command("seed_data")
        admin = User.objects.create_user(
            username="api_admin",
            email="api_admin@college.edu",
            password="StrongPass!123",
            role=User.Role.COLLEGE_ADMIN,
        )
        self.client.force_login(admin)

        for url_name in [
            "reports:api-departments-list",
            "reports:api-programmes-list",
            "reports:api-subjects-list",
            "reports:api-students-list",
            "reports:api_dashboard_stats",
        ]:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200)

        stats = self.client.get(reverse("reports:api_dashboard_stats")).json()
        self.assertEqual(stats["cards"]["total_departments"], 8)
        self.assertEqual(stats["cards"]["total_programmes"], 20)
