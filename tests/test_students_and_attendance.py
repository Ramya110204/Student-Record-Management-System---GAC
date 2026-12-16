from datetime import date
from decimal import Decimal
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.academics.models import AcademicYear
from apps.attendance.models import Attendance
from apps.attendance.services import get_student_attendance_summary
from apps.curriculum.models import Curriculum, Subject, SubjectType
from apps.departments.models import Department
from apps.faculty.models import Faculty, FacultySubjectAssignment
from apps.programmes.models import Programme
from apps.students.models import Guardian, Student, StudentEnrollment
from apps.students.services import enroll_student_in_semester, promote_student_semester


class StudentsAndAttendanceTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin_stu",
            email="admin_stu@college.edu",
            password="StrongPass!123",
            role=User.Role.COLLEGE_ADMIN,
        )
        self.dept = Department.objects.create(
            code="CS", name="Department of Computer Science", short_name="Computer Science"
        )
        self.prog = Programme.objects.create(
            code="MSC-CS",
            name="M.Sc. Computer Science",
            department=self.dept,
            academic_level=Programme.AcademicLevel.PG,
            duration_years=2,
            total_semesters=2,
        )
        self.year = AcademicYear.objects.create(
            name="2025-2026",
            start_date=date(2025, 6, 1),
            end_date=date(2026, 5, 31),
            is_current=True,
        )
        self.subject = Subject.objects.create(
            code="CS101",
            name="Cyber Security",
            primary_department=self.dept,
            academic_level=Subject.LevelChoices.PG,
        )
        self.curriculum = Curriculum.objects.create(
            programme=self.prog,
            subject=self.subject,
            academic_year=self.year,
            semester_number=1,
            credits=4,
            subject_type=SubjectType.CORE,
        )

    def test_student_crud_and_duplicate_prevention(self):
        self.client.force_login(self.admin)
        resp = self.client.post(
            reverse("students:create"),
            {
                "first_name": "Kiran",
                "last_name": "Raj",
                "date_of_birth": "2003-04-12",
                "gender": Student.Gender.MALE,
                "email": "kiran.raj@student.college.edu",
                "mobile_number": "9876543210",
                "address": "10 Main St",
                "city": "Chennai",
                "state": "Tamil Nadu",
                "pin_code": "600001",
                "admission_date": "2025-06-15",
                "academic_year": self.year.pk,
                "academic_level": Programme.AcademicLevel.PG,
                "department": self.dept.pk,
                "programme": self.prog.pk,
                "current_semester": 1,
                "admission_type": Student.AdmissionType.REGULAR,
                "study_status": Student.StudyStatus.FULL_TIME,
                "student_status": Student.StudentStatus.ACTIVE,
                "create_user_account": True,
                "guardian-guardian_name": "Rajesh",
                "guardian-relationship": Guardian.Relationship.FATHER,
                "guardian-mobile_number": "9876500000",
                "guardian-email": "rajesh@example.com",
                "guardian-address": "10 Main St, Chennai",
            },
        )
        self.assertEqual(resp.status_code, 302)
        student = Student.objects.get(email="kiran.raj@student.college.edu")
        self.assertTrue(student.register_number)
        self.assertEqual(student.subject_enrollments.count(), 1)

        # Duplicate email blocked
        dup_resp = self.client.post(
            reverse("students:create"),
            {
                "first_name": "Another",
                "last_name": "Student",
                "date_of_birth": "2003-04-12",
                "gender": Student.Gender.FEMALE,
                "email": "kiran.raj@student.college.edu",
                "mobile_number": "9876543211",
                "address": "11 Main St",
                "city": "Chennai",
                "state": "Tamil Nadu",
                "pin_code": "600001",
                "admission_date": "2025-06-15",
                "academic_year": self.year.pk,
                "academic_level": Programme.AcademicLevel.PG,
                "department": self.dept.pk,
                "programme": self.prog.pk,
                "current_semester": 1,
                "admission_type": Student.AdmissionType.REGULAR,
                "study_status": Student.StudyStatus.FULL_TIME,
                "student_status": Student.StudentStatus.ACTIVE,
                "guardian-guardian_name": "Parent",
                "guardian-relationship": Guardian.Relationship.FATHER,
                "guardian-mobile_number": "9876500001",
                "guardian-address": "11 Main St",
            },
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertEqual(Student.objects.count(), 1)

        # Student list displays Remove instead of Archive and removes student cleanly
        list_resp = self.client.get(reverse("students:list"))
        self.assertContains(list_resp, ">Remove</button>")
        self.assertNotContains(list_resp, ">Archive</button>")
        del_resp = self.client.post(reverse("students:delete", args=[student.pk]))
        self.assertRedirects(del_resp, reverse("students:list"))
        student.refresh_from_db()
        self.assertTrue(student.is_deleted)

    def test_semester_promotion_and_graduation(self):
        student = Student.objects.create(
            student_id="STU2025999",
            register_number="25MSC999",
            first_name="Lakshmi",
            last_name="Narayanan",
            date_of_birth=date(2002, 5, 1),
            gender=Student.Gender.FEMALE,
            email="lakshmi@student.college.edu",
            mobile_number="9999988888",
            address="Street 1",
            city="Madurai",
            state="Tamil Nadu",
            pin_code="625001",
            admission_number="ADM2025999",
            admission_date=date(2025, 6, 1),
            academic_year=self.year,
            academic_level=Programme.AcademicLevel.PG,
            department=self.dept,
            programme=self.prog,
            current_semester=1,
        )
        enroll_student_in_semester(student=student, academic_year=self.year, semester_number=1)
        res1 = promote_student_semester(student=student, target_academic_year=self.year)
        self.assertFalse(res1["graduated"])
        self.assertEqual(student.current_semester, 2)

        res2 = promote_student_semester(student=student, target_academic_year=self.year)
        self.assertTrue(res2["graduated"])
        self.assertEqual(student.student_status, Student.StudentStatus.GRADUATED)

    def test_attendance_percentage_and_duplicate_constraint(self):
        student = Student.objects.create(
            student_id="STU2025888",
            register_number="25MSC888",
            first_name="Surya",
            last_name="Prakash",
            date_of_birth=date(2002, 8, 10),
            gender=Student.Gender.MALE,
            email="surya@student.college.edu",
            mobile_number="9999977777",
            address="Street 2",
            city="Coimbatore",
            state="Tamil Nadu",
            pin_code="641001",
            admission_number="ADM2025888",
            admission_date=date(2025, 6, 1),
            academic_year=self.year,
            academic_level=Programme.AcademicLevel.PG,
            department=self.dept,
            programme=self.prog,
            current_semester=1,
        )
        Attendance.objects.create(
            student=student,
            subject=self.subject,
            curriculum=self.curriculum,
            academic_year=self.year,
            semester_number=1,
            date=date(2025, 8, 1),
            status=Attendance.Status.PRESENT,
        )
        Attendance.objects.create(
            student=student,
            subject=self.subject,
            curriculum=self.curriculum,
            academic_year=self.year,
            semester_number=1,
            date=date(2025, 8, 2),
            status=Attendance.Status.PRESENT,
        )
        Attendance.objects.create(
            student=student,
            subject=self.subject,
            curriculum=self.curriculum,
            academic_year=self.year,
            semester_number=1,
            date=date(2025, 8, 3),
            status=Attendance.Status.ABSENT,
        )
        summary = get_student_attendance_summary(student)
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["present"], 2)
        self.assertEqual(summary["percentage"], Decimal("66.67"))

        with self.assertRaises(IntegrityError):
            Attendance.objects.create(
                student=student,
                subject=self.subject,
                academic_year=self.year,
                semester_number=1,
                date=date(2025, 8, 1),
                status=Attendance.Status.ABSENT,
            )

    def test_faculty_can_only_access_assigned_subjects_for_attendance(self):
        fac_user = User.objects.create_user(
            username="fac_test",
            email="fac_test@college.edu",
            password="StrongPass!123",
            role=User.Role.FACULTY,
            department=self.dept,
        )
        fac = Faculty.objects.create(
            user=fac_user,
            employee_id="FAC900",
            department=self.dept,
            email="fac_test@college.edu",
        )
        other_subj = Subject.objects.create(
            code="CS999",
            name="Unassigned Subject",
            primary_department=self.dept,
        )
        other_curr = Curriculum.objects.create(
            programme=self.prog,
            subject=other_subj,
            academic_year=self.year,
            semester_number=1,
        )
        FacultySubjectAssignment.objects.create(faculty=fac, curriculum=self.curriculum)

        self.client.force_login(fac_user)
        ok_resp = self.client.get(
            reverse("attendance:mark"),
            {"curriculum": self.curriculum.pk, "date": "2025-08-10"},
        )
        self.assertEqual(ok_resp.status_code, 200)

        denied_resp = self.client.get(
            reverse("attendance:mark"),
            {"curriculum": other_curr.pk, "date": "2025-08-10"},
        )
        self.assertEqual(denied_resp.status_code, 404)

    def test_student_edit_stores_and_displays_semester_and_enrollment(self):
        self.client.force_login(self.admin)
        student = Student.objects.create(
            student_id="STULAK001",
            register_number="25MCA002",
            first_name="Divya",
            last_name="Lakshmi",
            date_of_birth=date(2004, 2, 24),
            gender=Student.Gender.FEMALE,
            email="divya.lakshmi@student.college.edu",
            mobile_number="9840010001",
            address="12 College Road",
            city="Chennai",
            state="Tamil Nadu",
            pin_code="600001",
            admission_number="ADM002",
            admission_date=date(2024, 6, 15),
            academic_year=self.year,
            academic_level=Programme.AcademicLevel.PG,
            department=self.dept,
            programme=self.prog,
            current_semester=1,
            student_status=Student.StudentStatus.GRADUATED,
            graduation_year=2025,
        )
        Guardian.objects.create(
            student=student,
            guardian_name="Parent of Divya",
            relationship=Guardian.Relationship.FATHER,
            mobile_number="9840010001",
            address="12 College Road",
        )

        resp = self.client.post(
            reverse("students:edit", args=[student.pk]),
            {
                "student_id": student.student_id,
                "register_number": student.register_number,
                "first_name": student.first_name,
                "last_name": student.last_name,
                "date_of_birth": "2004-02-24",
                "gender": student.gender,
                "email": student.email,
                "mobile_number": student.mobile_number,
                "address": student.address,
                "city": student.city,
                "state": student.state,
                "pin_code": student.pin_code,
                "admission_number": student.admission_number,
                "admission_date": "2024-06-15",
                "academic_year": self.year.pk,
                "academic_level": student.academic_level,
                "department": self.dept.pk,
                "programme": self.prog.pk,
                "current_semester": 2,
                "admission_type": student.admission_type,
                "study_status": student.study_status,
                "student_status": Student.StudentStatus.GRADUATED,
                "graduation_year": 2025,
                "guardian-guardian_name": "Parent of Divya",
                "guardian-relationship": Guardian.Relationship.FATHER,
                "guardian-mobile_number": "9840010001",
                "guardian-email": "",
                "guardian-address": "12 College Road",
            },
        )
        self.assertRedirects(resp, reverse("students:detail", args=[student.pk]))
        student.refresh_from_db()
        self.assertEqual(student.current_semester, 2)
        self.assertTrue(
            StudentEnrollment.objects.filter(
                student=student,
                programme=self.prog,
                academic_year=self.year,
                semester_number=2,
                status=StudentEnrollment.Status.COMPLETED,
            ).exists()
        )

        list_resp = self.client.get(reverse("students:list"))
        self.assertContains(list_resp, "Sem 2")

        detail_resp = self.client.get(reverse("students:detail", args=[student.pk]))
        self.assertContains(detail_resp, "Semester 2 / 2")
        self.assertContains(detail_resp, "2025-2025")
