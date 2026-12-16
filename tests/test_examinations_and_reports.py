from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.academics.models import AcademicYear
from apps.curriculum.models import Curriculum, Subject
from apps.departments.models import Department
from apps.examinations.models import Examination, Marks, Result
from apps.examinations.services import ensure_default_grading_rules
from apps.programmes.models import Programme
from apps.students.models import Student


class ExaminationsAndReportsTests(TestCase):
    def setUp(self):
        ensure_default_grading_rules()
        self.admin = User.objects.create_user(
            username="admin_exam",
            email="admin_exam@college.edu",
            password="StrongPass!123",
            role=User.Role.COLLEGE_ADMIN,
        )
        self.dept = Department.objects.create(
            code="IT", name="Department of Information Technology", short_name="IT"
        )
        self.prog = Programme.objects.create(
            code="BSC-IT",
            name="B.Sc. Information Technology",
            department=self.dept,
            academic_level=Programme.AcademicLevel.UG,
            duration_years=3,
            total_semesters=6,
        )
        self.year = AcademicYear.objects.create(
            name="2025-2026",
            start_date=date(2025, 6, 1),
            end_date=date(2026, 5, 31),
            is_current=True,
        )
        self.subject = Subject.objects.create(
            code="IT101", name="Cloud Computing and Big Data", primary_department=self.dept
        )
        self.curriculum = Curriculum.objects.create(
            programme=self.prog,
            subject=self.subject,
            academic_year=self.year,
            semester_number=1,
        )
        self.stu_user = User.objects.create_user(
            username="stu_it",
            email="stu_it@college.edu",
            password="StrongPass!123",
            role=User.Role.STUDENT,
        )
        self.student = Student.objects.create(
            user=self.stu_user,
            student_id="STU2025777",
            register_number="25IT777",
            first_name="Nithya",
            last_name="S",
            date_of_birth=date(2005, 3, 15),
            gender=Student.Gender.FEMALE,
            email="stu_it@college.edu",
            mobile_number="9888877777",
            address="Road 5",
            city="Chennai",
            state="Tamil Nadu",
            pin_code="600001",
            admission_number="ADM2025777",
            admission_date=date(2025, 6, 1),
            academic_year=self.year,
            academic_level=Programme.AcademicLevel.UG,
            department=self.dept,
            programme=self.prog,
            current_semester=1,
        )
        self.exam = Examination.objects.create(
            name="Semester I Examination",
            exam_type=Examination.ExamType.SEMESTER,
            academic_year=self.year,
            programme=self.prog,
            semester_number=1,
        )

    def test_marks_validation_bounds(self):
        bad_marks = Marks(
            examination=self.exam,
            student=self.student,
            subject=self.subject,
            max_marks=Decimal("100.00"),
            marks_obtained=Decimal("120.00"),
        )
        with self.assertRaises(ValidationError):
            bad_marks.full_clean()

        neg_marks = Marks(
            examination=self.exam,
            student=self.student,
            subject=self.subject,
            max_marks=Decimal("100.00"),
            marks_obtained=Decimal("-5.00"),
        )
        with self.assertRaises(ValidationError):
            neg_marks.full_clean()

    def test_marks_entry_result_publication_and_student_visibility(self):
        self.client.force_login(self.admin)
        resp = self.client.post(
            f"{reverse('examinations:enter_marks', args=[self.exam.pk])}?curriculum={self.curriculum.pk}",
            {
                "curriculum_id": self.curriculum.pk,
                "max_marks": "100",
                f"marks_{self.student.pk}": "86",
                f"remarks_{self.student.pk}": "Very good",
            },
        )
        self.assertEqual(resp.status_code, 302)
        result_obj = Result.objects.get(examination=self.exam, student=self.student)
        self.assertEqual(result_obj.overall_grade, "A+")
        self.assertFalse(result_obj.is_published)

        # Student cannot see unpublished result
        self.client.force_login(self.stu_user)
        stu_res_page = self.client.get(reverse("examinations:result_list"))
        self.assertNotContains(stu_res_page, "Semester I Examination")
        self.assertEqual(
            self.client.get(reverse("examinations:result_detail", args=[result_obj.pk])).status_code,
            403,
        )

        # Admin publishes results -> now student sees it
        self.client.force_login(self.admin)
        self.client.post(reverse("examinations:publish", args=[self.exam.pk]))
        self.client.force_login(self.stu_user)
        stu_res_page = self.client.get(reverse("examinations:result_list"))
        self.assertContains(stu_res_page, "Semester I Examination")
        self.assertEqual(
            self.client.get(reverse("examinations:result_detail", args=[result_obj.pk])).status_code,
            200,
        )

    def test_reports_and_exports_csv_xlsx_pdf(self):
        self.client.force_login(self.admin)
        self.student.student_status = Student.StudentStatus.GRADUATED
        self.student.save(update_fields=["student_status"])
        html_resp = self.client.get(
            reverse("reports:reports"),
            {"report_type": "student_master"},
        )
        self.assertEqual(html_resp.status_code, 200)
        self.assertContains(html_resp, "Sem 1")
        for fmt, expected_ct in [
            ("csv", "text/csv"),
            ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
            ("pdf", "application/pdf"),
        ]:
            resp = self.client.get(
                reverse("reports:reports"),
                {"report_type": "student_master", "export": fmt},
            )
            self.assertEqual(resp.status_code, 200)
            self.assertIn(expected_ct, resp["Content-Type"])
            self.assertGreater(len(resp.content), 0)

    def test_global_search_and_dashboard(self):
        self.client.force_login(self.admin)
        dash = self.client.get(reverse("reports:dashboard"))
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, "Total Students")

        search = self.client.get(reverse("reports:search"), {"q": "25IT777"})
        self.assertEqual(search.status_code, 200)
        self.assertContains(search, "Nithya")

    def test_invalid_query_filters_and_dates_do_not_crash(self):
        self.client.force_login(self.admin)
        for url, params in [
            (reverse("reports:reports"), {"department": "abc", "semester": "xyz"}),
            (reverse("programmes:list"), {"department": "bad"}),
            (reverse("curriculum:curriculum_list"), {"programme": "bad", "semester": "bad"}),
            (reverse("attendance:list"), {"subject": "bad", "month": "2025-99"}),
            (reverse("examinations:list"), {"programme": "bad", "academic_year": "bad"}),
            (reverse("examinations:result_list"), {"examination": "bad"}),
            (reverse("students:enrollment_list"), {"programme": "bad", "academic_year": "bad"}),
        ]:
            resp = self.client.get(url, params)
            self.assertEqual(resp.status_code, 200, f"Failed on {url} with {params}")
