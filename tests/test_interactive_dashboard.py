import json
from datetime import date
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.academics.models import AcademicYear
from apps.departments.models import Department
from apps.programmes.models import Programme
from apps.students.models import Student


class InteractiveDashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data")
        cls.admin = User.objects.create_user(
            username="dash_admin",
            email="dash_admin@college.edu",
            password="StrongPass!123",
            role=User.Role.COLLEGE_ADMIN,
        )
        cls.dept_cs = Department.objects.get(code="CS")
        cls.dept_com = Department.objects.get(code="COM")
        cls.hod_cs = User.objects.create_user(
            username="hod_cs_dash",
            email="hod_cs_dash@college.edu",
            password="StrongPass!123",
            role=User.Role.DEPARTMENT_HEAD,
            department=cls.dept_cs,
        )
        cls.student_user = User.objects.create_user(
            username="stu_dash",
            email="stu_dash@college.edu",
            password="StrongPass!123",
            role=User.Role.STUDENT,
        )

    def test_dashboard_kpi_links_and_live_chart_metadata(self):
        self.client.force_login(self.admin)
        resp = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(resp.status_code, 200)

        students_url = reverse("students:list")
        self.assertContains(resp, f'href="{students_url}"')
        self.assertContains(resp, f'href="{students_url}?academic_level=UG"')
        self.assertContains(resp, f'href="{students_url}?academic_level=PG"')
        self.assertContains(resp, f'href="{reverse("departments:list")}"')
        self.assertContains(resp, f'href="{reverse("programmes:list")}"')
        self.assertContains(resp, f'href="{students_url}?status=ACTIVE"')
        self.assertContains(resp, f'href="{students_url}?status=GRADUATED"')

        charts_data = json.loads(resp.context["charts_json"])
        self.assertEqual(
            len(charts_data["department"]["ids"]),
            len(charts_data["department"]["labels"]),
        )
        self.assertEqual(charts_data["ug_pg"]["levels"], ["UG", "PG"])
        self.assertEqual(
            resp.context["cards"]["total_students"],
            Student.objects.filter(is_deleted=False).count(),
        )
        self.assertEqual(
            resp.context["cards"]["total_ug_students"],
            Student.objects.filter(is_deleted=False, academic_level="UG").count(),
        )
        self.assertEqual(
            resp.context["cards"]["total_pg_students"],
            Student.objects.filter(is_deleted=False, academic_level="PG").count(),
        )

    def test_student_list_filters_sorting_search_and_counts(self):
        self.client.force_login(self.admin)

        # Total students
        all_resp = self.client.get(reverse("students:list"))
        self.assertEqual(all_resp.status_code, 200)
        self.assertEqual(
            all_resp.context["total_count"],
            Student.objects.filter(is_deleted=False).count(),
        )

        # UG filter
        ug_resp = self.client.get(reverse("students:list"), {"academic_level": "UG"})
        self.assertEqual(ug_resp.status_code, 200)
        self.assertEqual(
            ug_resp.context["total_count"],
            Student.objects.filter(is_deleted=False, academic_level="UG").count(),
        )
        for s in ug_resp.context["page_obj"]:
            self.assertEqual(s.academic_level, "UG")

        # PG filter (using ?level=PG alias as well)
        pg_resp = self.client.get(reverse("students:list"), {"level": "PG"})
        self.assertEqual(pg_resp.status_code, 200)
        self.assertEqual(
            pg_resp.context["total_count"],
            Student.objects.filter(is_deleted=False, academic_level="PG").count(),
        )
        for s in pg_resp.context["page_obj"]:
            self.assertEqual(s.academic_level, "PG")

        # Department chart click filter
        cs_resp = self.client.get(reverse("students:list"), {"department": self.dept_cs.pk})
        self.assertEqual(cs_resp.status_code, 200)
        self.assertEqual(
            cs_resp.context["total_count"],
            Student.objects.filter(is_deleted=False, department=self.dept_cs).count(),
        )
        for s in cs_resp.context["page_obj"]:
            self.assertEqual(s.department_id, self.dept_cs.pk)

        # Search by full name and register number
        search_resp = self.client.get(reverse("students:list"), {"q": "Aravind Kumar"})
        self.assertEqual(search_resp.context["total_count"], 1)
        self.assertContains(search_resp, "24BSCCS001")

        # Graduated student list hides the Semester filter and Sem column and shows Batch column
        grad_resp = self.client.get(reverse("students:list"), {"status": "GRADUATED"})
        self.assertEqual(grad_resp.status_code, 200)
        self.assertNotContains(grad_resp, "sort=semester")
        self.assertNotContains(grad_resp, "Sem 4")
        self.assertNotContains(grad_resp, "Batch / Graduated")
        self.assertContains(grad_resp, "2023-2025")

        # Sorting & invalid query param resilience
        sorted_resp = self.client.get(
            reverse("students:list"),
            {"sort": "name", "dir": "desc", "department": "invalid_id", "semester": "999"},
        )
        self.assertEqual(sorted_resp.status_code, 200)

    def test_pagination_preserves_filters_and_profile_links_work(self):
        year = AcademicYear.objects.first()
        prog = Programme.objects.get(code="BSC-CS")
        # Add 22 extra UG students so pagination (>20 per page) activates
        for i in range(1, 23):
            Student.objects.create(
                student_id=f"STUPAG{i:03d}",
                register_number=f"25PAG{i:03d}",
                first_name=f"Student{i:02d}",
                last_name="Test",
                date_of_birth=date(2005, 1, 1),
                gender=Student.Gender.MALE,
                email=f"pag{i}@student.college.edu",
                mobile_number=f"9800000{i:03d}",
                address="1 Campus",
                city="Chennai",
                state="Tamil Nadu",
                pin_code="600001",
                admission_number=f"ADMPAG{i:03d}",
                admission_date=date(2025, 6, 1),
                academic_year=year,
                academic_level=Programme.AcademicLevel.UG,
                department=self.dept_cs,
                programme=prog,
                current_semester=1,
            )

        self.client.force_login(self.admin)
        page2 = self.client.get(
            reverse("students:list"), {"academic_level": "UG", "page": 2}
        )
        self.assertEqual(page2.status_code, 200)
        self.assertTrue(page2.context["page_obj"].has_previous())
        self.assertContains(page2, "academic_level=UG")

        first_student = page2.context["page_obj"][0]
        detail_resp = self.client.get(reverse("students:detail", args=[first_student.pk]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, first_student.register_number)

    def test_unauthorized_access_blocked_and_hod_scoped(self):
        self.client.force_login(self.student_user)
        self.assertEqual(self.client.get(reverse("students:list")).status_code, 403)

        self.client.force_login(self.hod_cs)
        hod_resp = self.client.get(reverse("students:list"))
        self.assertEqual(hod_resp.status_code, 200)
        for s in hod_resp.context["page_obj"]:
            self.assertEqual(s.department_id, self.dept_cs.pk)

        com_student = Student.objects.filter(department=self.dept_com, is_deleted=False).first()
        self.assertEqual(
            self.client.get(reverse("students:detail", args=[com_student.pk])).status_code,
            403,
        )
