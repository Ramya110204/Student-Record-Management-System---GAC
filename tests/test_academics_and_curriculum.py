from datetime import date
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.academics.models import AcademicYear, Semester
from apps.audit.models import AuditLog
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

    def test_semester_delete_on_list_page(self):
        sem = Semester.objects.create(
            academic_year=self.year,
            semester_number=1,
            name="Semester I",
        )
        list_resp = self.client.get(reverse("academics:semester_list"))
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, reverse("academics:semester_delete", args=[sem.pk]))
        self.assertContains(list_resp, "Delete")

        # GET request is not allowed on delete endpoint
        get_del = self.client.get(reverse("academics:semester_delete", args=[sem.pk]))
        self.assertEqual(get_del.status_code, 405)

        # Student cannot delete semesters
        student_user = User.objects.create_user(
            username="stu_acad",
            email="stu_acad@college.edu",
            password="StrongPass!123",
            role=User.Role.STUDENT,
        )
        self.client.force_login(student_user)
        forbid_resp = self.client.post(reverse("academics:semester_delete", args=[sem.pk]))
        self.assertEqual(forbid_resp.status_code, 403)
        self.assertTrue(Semester.objects.filter(pk=sem.pk).exists())

        # Faculty/Staff can delete semesters like Admin
        faculty_user = User.objects.create_user(
            username="fac_acad",
            email="fac_acad@college.edu",
            password="StrongPass!123",
            role=User.Role.FACULTY,
        )
        self.client.force_login(faculty_user)
        del_resp = self.client.post(
            reverse("academics:semester_delete", args=[sem.pk]),
            {"academic_year": str(self.year.pk)},
        )
        self.assertRedirects(
            del_resp, f"{reverse('academics:semester_list')}?academic_year={self.year.pk}"
        )
        self.assertFalse(Semester.objects.filter(pk=sem.pk).exists())
        self.assertTrue(
            AuditLog.objects.filter(
                model_name="Semester",
                action=AuditLog.Action.DELETE,
                object_id=str(sem.pk),
            ).exists()
        )

    def test_subject_archive_and_restore_flow(self):
        self.client.force_login(self.admin)
        subj = Subject.objects.create(
            code="SUB999",
            name="Biometrics",
            primary_department=self.dept,
            academic_level=Subject.LevelChoices.UG,
            default_credits=4,
            subject_type=SubjectType.CORE,
        )
        arch_resp = self.client.post(reverse("curriculum:subject_delete", args=[subj.pk]))
        self.assertRedirects(arch_resp, reverse("curriculum:subject_list"))
        subj.refresh_from_db()
        self.assertTrue(subj.is_deleted)
        self.assertFalse(subj.is_active)

        # Default Subjects page still displays the archived subject with a Restore button
        default_list = self.client.get(reverse("curriculum:subject_list"))
        self.assertEqual(default_list.status_code, 200)
        self.assertContains(default_list, "SUB999")
        self.assertContains(default_list, "Archived")
        self.assertContains(default_list, reverse("curriculum:subject_restore", args=[subj.pk]))

        archived_list = self.client.get(reverse("curriculum:subject_list"), {"status": "archived"})
        self.assertEqual(archived_list.status_code, 200)
        self.assertContains(archived_list, "SUB999")
        self.assertContains(archived_list, reverse("curriculum:subject_restore", args=[subj.pk]))

        rest_resp = self.client.post(reverse("curriculum:subject_restore", args=[subj.pk]))
        self.assertRedirects(rest_resp, reverse("curriculum:subject_list"))
        subj.refresh_from_db()
        self.assertFalse(subj.is_deleted)
        self.assertTrue(subj.is_active)

    def test_department_and_programme_archive_and_restore_flow(self):
        self.client.force_login(self.admin)
        dept = Department.objects.create(
            code="STAT", name="Department of Statistics", short_name="Statistics"
        )
        prog = Programme.objects.create(
            code="BSC-STAT",
            name="B.Sc. Statistics",
            department=dept,
            academic_level=Programme.AcademicLevel.UG,
            duration_years=3,
            total_semesters=6,
        )

        # Archive programme -> still visible in Programmes list with Restore button -> restore it
        self.client.post(reverse("programmes:delete", args=[prog.pk]))
        prog.refresh_from_db()
        self.assertTrue(prog.is_deleted)
        prog_list = self.client.get(reverse("programmes:list"))
        self.assertContains(prog_list, "BSC-STAT")
        self.assertContains(prog_list, "Archived")
        self.assertContains(prog_list, reverse("programmes:restore", args=[prog.pk]))

        self.client.post(reverse("programmes:restore", args=[prog.pk]))
        prog.refresh_from_db()
        self.assertFalse(prog.is_deleted)
        self.assertTrue(prog.is_active)

        # Archive department -> still visible in Departments list with Restore button -> restore it
        self.client.post(reverse("departments:delete", args=[dept.pk]))
        dept.refresh_from_db()
        self.assertTrue(dept.is_deleted)
        dept_list = self.client.get(reverse("departments:list"))
        self.assertContains(dept_list, "STAT")
        self.assertContains(dept_list, "Archived")
        self.assertContains(dept_list, reverse("departments:restore", args=[dept.pk]))

        self.client.post(reverse("departments:restore", args=[dept.pk]))
        dept.refresh_from_db()
        self.assertFalse(dept.is_deleted)
        self.assertTrue(dept.is_active)
