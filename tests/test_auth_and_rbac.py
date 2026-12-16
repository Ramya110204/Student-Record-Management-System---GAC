from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.departments.models import Department
from apps.faculty.models import Faculty


class AuthenticationAndRBACTests(TestCase):
    def setUp(self):
        cache.clear()
        self.dept_cs = Department.objects.create(
            code="CS", name="Department of Computer Science", short_name="Computer Science"
        )
        self.super_admin = User.objects.create_user(
            username="superadmin",
            email="super@college.edu",
            password="StrongPass!123",
            role=User.Role.SUPER_ADMIN,
        )
        self.college_admin = User.objects.create_user(
            username="collegeadmin",
            email="admin@college.edu",
            password="StrongPass!123",
            role=User.Role.COLLEGE_ADMIN,
        )
        self.hod = User.objects.create_user(
            username="hod_cs",
            email="hod@college.edu",
            password="StrongPass!123",
            role=User.Role.DEPARTMENT_HEAD,
            department=self.dept_cs,
        )
        self.student_user = User.objects.create_user(
            username="student1",
            email="stu1@college.edu",
            password="StrongPass!123",
            role=User.Role.STUDENT,
        )

    def test_login_and_logout_flow(self):
        resp = self.client.post(
            reverse("accounts:login"),
            {"username": "collegeadmin", "password": "StrongPass!123", "next": "//evil.com"},
        )
        self.assertRedirects(resp, reverse("reports:dashboard"))
        logout_resp = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(logout_resp, reverse("accounts:login"))

    def test_portal_role_mismatch_blocked(self):
        resp = self.client.post(
            reverse("accounts:login_admin"),
            {"username": "student1", "password": "StrongPass!123"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.wsgi_request.user.is_authenticated)

    def test_login_rate_limiting(self):
        url = reverse("accounts:login")
        for _ in range(5):
            self.client.post(url, {"username": "collegeadmin", "password": "WrongPassword"})
        blocked_resp = self.client.post(
            url, {"username": "collegeadmin", "password": "StrongPass!123"}
        )
        self.assertEqual(blocked_resp.status_code, 429)

    def test_user_management_and_audit_restricted_to_super_admin(self):
        self.client.force_login(self.college_admin)
        self.assertEqual(self.client.get(reverse("accounts:user_list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("audit:list")).status_code, 403)

        self.client.force_login(self.super_admin)
        self.assertEqual(self.client.get(reverse("accounts:user_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("audit:list")).status_code, 200)

    def test_student_cannot_access_admin_or_staff_modules(self):
        self.client.force_login(self.student_user)
        self.assertEqual(self.client.get(reverse("students:list")).status_code, 403)
        self.assertEqual(self.client.get(reverse("departments:create")).status_code, 403)
        self.assertEqual(self.client.get(reverse("reports:reports")).status_code, 403)

    def test_hod_cannot_delete_department_or_create_programme(self):
        self.client.force_login(self.hod)
        self.assertEqual(self.client.get(reverse("departments:create")).status_code, 403)
        self.assertEqual(self.client.get(reverse("programmes:create")).status_code, 403)

    def test_faculty_can_manage_records_except_faculty_and_student_view_only(self):
        faculty_user = User.objects.create_user(
            username="staff_mgr",
            email="staff_mgr@college.edu",
            password="StrongPass!123",
            role=User.Role.FACULTY,
            department=self.dept_cs,
        )
        target_fac_user = User.objects.create_user(
            username="target_fac",
            email="target_fac@college.edu",
            password="StrongPass!123",
            role=User.Role.FACULTY,
            department=self.dept_cs,
        )
        fac_obj = Faculty.objects.create(
            user=target_fac_user,
            employee_id="FAC777",
            department=self.dept_cs,
            email="target_fac@college.edu",
        )

        # Staff/Faculty can add/edit/delete departments like admin
        self.client.force_login(faculty_user)
        self.assertEqual(self.client.get(reverse("students:create")).status_code, 200)
        dept_resp = self.client.post(
            reverse("departments:create"),
            {"code": "STAT", "name": "Department of Statistics", "short_name": "Statistics", "is_active": True},
        )
        self.assertRedirects(dept_resp, reverse("departments:list"))
        created_dept = Department.objects.get(code="STAT")
        self.assertEqual(self.client.get(reverse("departments:edit", args=[created_dept.pk])).status_code, 200)
        del_dept = self.client.post(reverse("departments:delete", args=[created_dept.pk]))
        self.assertRedirects(del_dept, reverse("departments:list"))
        created_dept.refresh_from_db()
        self.assertTrue(created_dept.is_deleted)

        # Only Admin can add/edit/delete Faculty details
        self.assertEqual(self.client.get(reverse("faculty:create")).status_code, 403)
        self.assertEqual(self.client.get(reverse("faculty:edit", args=[fac_obj.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("faculty:delete", args=[fac_obj.pk])).status_code, 403)

        self.client.force_login(self.college_admin)
        self.assertEqual(self.client.get(reverse("faculty:create")).status_code, 200)
        self.assertEqual(self.client.get(reverse("faculty:edit", args=[fac_obj.pk])).status_code, 200)

        # Student can only view personal details, blocked from all edit/delete endpoints
        self.client.force_login(self.student_user)
        self.assertEqual(self.client.get(reverse("students:create")).status_code, 403)
        self.assertEqual(self.client.get(reverse("faculty:create")).status_code, 403)
        self.assertEqual(self.client.get(reverse("faculty:edit", args=[fac_obj.pk])).status_code, 403)
