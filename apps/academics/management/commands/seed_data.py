"""Idempotent management command to seed Arts & Science college SRMS academic data."""

from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import SystemSetting, User
from apps.academics.models import AcademicYear, Semester
from apps.attendance.models import Attendance
from apps.curriculum.models import Curriculum, Subject, SubjectType
from apps.departments.models import Department
from apps.examinations.models import Examination, Marks
from apps.examinations.services import (
    compute_marks_grade_and_status,
    ensure_default_grading_rules,
    publish_examination_results,
)
from apps.faculty.models import Faculty, FacultySubjectAssignment
from apps.programmes.models import Programme
from apps.students.models import Guardian, Student
from apps.students.services import enroll_student_in_semester


DEPARTMENTS_DATA = [
    ("CS", "Department of Computer Science", "Computer Science"),
    ("CA", "Department of Computer Applications", "Computer Applications"),
    ("IT", "Department of Information Technology", "Information Technology"),
    ("DS", "Department of Data Science", "Data Science"),
    ("AI", "Department of Artificial Intelligence", "Artificial Intelligence"),
    ("MAT", "Department of Mathematics", "Mathematics"),
    ("STA", "Department of Statistics", "Statistics"),
    ("COM", "Department of Commerce", "Commerce"),
]

UG_PROGRAMMES = [
    ("BSC-CS", "B.Sc. Computer Science", "CS"),
    ("BCA", "Bachelor of Computer Applications (BCA)", "CA"),
    ("BSC-IT", "B.Sc. Information Technology", "IT"),
    ("BSC-DS", "B.Sc. Data Science", "DS"),
    ("BSC-AI", "B.Sc. Artificial Intelligence", "AI"),
    ("BSC-MAT", "B.Sc. Mathematics", "MAT"),
    ("BSC-STA", "B.Sc. Statistics", "STA"),
    ("BCOM-GEN", "B.Com. General", "COM"),
    ("BCOM-CA", "B.Com. Computer Applications", "COM"),
    ("BCOM-BA", "B.Com. Business Analytics", "COM"),
]

PG_PROGRAMMES = [
    ("MSC-CS", "M.Sc. Computer Science", "CS"),
    ("MCA", "Master of Computer Applications (MCA)", "CA"),
    ("MSC-IT", "M.Sc. Information Technology", "IT"),
    ("MSC-DS", "M.Sc. Data Science", "DS"),
    ("MSC-AI", "M.Sc. Artificial Intelligence", "AI"),
    ("MSC-MAT", "M.Sc. Mathematics", "MAT"),
    ("MSC-STA", "M.Sc. Statistics", "STA"),
    ("MCOM", "M.Com.", "COM"),
    ("MCOM-CA", "M.Com. Computer Applications", "COM"),
    ("MCOM-BA", "M.Com. Business Analytics", "COM"),
]

MANDATORY_SUBJECTS = [
    ("SUB101", "Metaverse", "CS", "UG", 4, SubjectType.ELECTIVE),
    ("SUB102", "Python and R Programming for Data Science", "DS", "BOTH", 4, SubjectType.CORE),
    ("SUB103", "Artificial Intelligence and Soft Computing", "AI", "BOTH", 4, SubjectType.CORE),
    ("SUB104", "Cloud Computing and Big Data", "IT", "BOTH", 4, SubjectType.CORE),
    ("SUB105", "Mobile Computing", "CA", "UG", 4, SubjectType.CORE),
    ("SUB106", "Internet of Things (IoT)", "IT", "UG", 4, SubjectType.CORE),
    ("SUB107", "Data Analytics Using Python", "DS", "BOTH", 4, SubjectType.CORE),
    ("SUB108", "Statistics for Computer Science", "STA", "UG", 4, SubjectType.CORE),
    ("SUB109", "Cyber Security", "CS", "BOTH", 4, SubjectType.CORE),
    ("SUB110", "Software Agents", "AI", "PG", 4, SubjectType.ELECTIVE),
    ("SUB111", "Digital Marketing", "COM", "UG", 3, SubjectType.SKILL_BASED),
    ("SUB112", "Design Thinking", "CA", "UG", 3, SubjectType.SKILL_BASED),
    ("SUB113", "Biometrics", "CA", "UG", 4, SubjectType.ELECTIVE),
]

# Department -> list of subject codes allocated across its programmes
DEPARTMENT_SUBJECT_ALLOCATIONS = {
    "CS": ["SUB101", "SUB102", "SUB103", "SUB110", "SUB109"],
    "CA": ["SUB105", "SUB112", "SUB113", "SUB102"],
    "IT": ["SUB104", "SUB109", "SUB106", "SUB105"],
    "DS": ["SUB102", "SUB107", "SUB108", "SUB103"],
    "AI": ["SUB103", "SUB110", "SUB106", "SUB102"],
    "MAT": ["SUB108", "SUB102"],
    "STA": ["SUB108", "SUB107"],
    "COM": ["SUB111", "SUB112", "SUB107"],
}


class Command(BaseCommand):
    help = "Seed Arts & Science college departments, programmes, subjects, curriculum, and sample records."

    @transaction.atomic
    def handle(self, *args, **options):
        SystemSetting.get_solo()
        ensure_default_grading_rules()

        # 1. Departments
        depts = {}
        for code, name, short_name in DEPARTMENTS_DATA:
            dept, _ = Department.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "short_name": short_name,
                    "description": f"{name} offering UG and PG programmes.",
                    "is_active": True,
                    "is_deleted": False,
                },
            )
            depts[code] = dept

        # 2. Programmes (10 UG + 10 PG)
        programmes = {}
        for code, name, dept_code in UG_PROGRAMMES:
            prog, _ = Programme.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "department": depts[dept_code],
                    "academic_level": Programme.AcademicLevel.UG,
                    "duration_years": 3,
                    "total_semesters": 6,
                    "is_active": True,
                    "is_deleted": False,
                },
            )
            programmes[code] = prog

        for code, name, dept_code in PG_PROGRAMMES:
            prog, _ = Programme.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "department": depts[dept_code],
                    "academic_level": Programme.AcademicLevel.PG,
                    "duration_years": 2,
                    "total_semesters": 4,
                    "is_active": True,
                    "is_deleted": False,
                },
            )
            programmes[code] = prog

        # 3. Academic Years & Semesters (all strictly before April 2025)
        AcademicYear.objects.get_or_create(
            name="2022-2023",
            defaults={
                "start_date": date(2022, 6, 1),
                "end_date": date(2023, 5, 31),
                "is_current": False,
                "is_active": True,
            },
        )
        year_2023, _ = AcademicYear.objects.get_or_create(
            name="2023-2024",
            defaults={
                "start_date": date(2023, 6, 1),
                "end_date": date(2024, 5, 31),
                "is_current": False,
                "is_active": True,
            },
        )
        year_2024, _ = AcademicYear.objects.get_or_create(
            name="2024-2025",
            defaults={
                "start_date": date(2024, 6, 1),
                "end_date": date(2025, 3, 31),
                "is_current": True,
                "is_active": True,
            },
        )

        semesters = {}
        roman = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI"}
        for sem_num in range(1, 7):
            sem, _ = Semester.objects.get_or_create(
                academic_year=year_2024,
                semester_number=sem_num,
                academic_level=Semester.LevelScope.ALL,
                defaults={
                    "name": f"Semester {roman[sem_num]}",
                    "start_date": date(2024, 6, 15) if sem_num == 1 else None,
                    "end_date": date(2025, 3, 25) if sem_num == 1 else None,
                    "is_current": sem_num == 1,
                    "is_active": True,
                },
            )
            semesters[sem_num] = sem

        # 4. 13 Mandatory Subjects
        subjects = {}
        for code, name, dept_code, level, credits, s_type in MANDATORY_SUBJECTS:
            subj, _ = Subject.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "primary_department": depts[dept_code],
                    "academic_level": level,
                    "default_credits": credits,
                    "subject_type": s_type,
                    "description": f"Arts & Science curriculum course: {name}.",
                    "is_active": True,
                    "is_deleted": False,
                },
            )
            subjects[code] = subj

        # 5. Flexible Curriculum Allocations (department-appropriate subjects per programme)
        curricula_by_prog = {}
        for prog_code, prog in programmes.items():
            dept_code = prog.department.code
            subj_codes = DEPARTMENT_SUBJECT_ALLOCATIONS.get(dept_code, [])
            curricula_by_prog[prog_code] = []
            for idx, subj_code in enumerate(subj_codes):
                subj = subjects[subj_code]
                # Distribute across semester 1 and 2 so semester 1 students immediately get subjects
                sem_num = 1 if idx < 3 else min(2, prog.total_semesters)
                curr, _ = Curriculum.objects.get_or_create(
                    programme=prog,
                    subject=subj,
                    academic_year=year_2024,
                    semester_number=sem_num,
                    defaults={
                        "semester": semesters.get(sem_num),
                        "credits": subj.default_credits,
                        "subject_type": subj.subject_type,
                        "is_active": True,
                    },
                )
                curricula_by_prog[prog_code].append(curr)

        # 6. Sample Faculty (without hardcoded admin passwords)
        sample_faculty_specs = [
            ("FAC001", "faculty_cs", "Ananya", "Raman", "ananya.raman@college.edu", "CS", "Associate Professor"),
            ("FAC002", "faculty_ca", "Karthik", "Subramanian", "karthik.s@college.edu", "CA", "Assistant Professor"),
            ("FAC003", "faculty_ds", "Meera", "Krishnan", "meera.k@college.edu", "DS", "Assistant Professor"),
            ("FAC004", "faculty_com", "Rajesh", "Natarajan", "rajesh.n@college.edu", "COM", "Professor"),
        ]
        for emp_id, uname, fname, lname, email, dcode, desig in sample_faculty_specs:
            user, created = User.objects.get_or_create(
                username=uname,
                defaults={
                    "first_name": fname,
                    "last_name": lname,
                    "email": email,
                    "role": User.Role.FACULTY,
                    "department": depts[dcode],
                    "is_active": True,
                },
            )
            if created:
                user.set_unusable_password()
                user.save(update_fields=["password"])
            fac, _ = Faculty.objects.get_or_create(
                employee_id=emp_id,
                defaults={
                    "user": user,
                    "department": depts[dcode],
                    "designation": desig,
                    "qualification": "M.Sc., Ph.D.",
                    "email": email,
                    "joining_date": date(2020, 7, 15),
                },
            )
            for p_code, curr_list in curricula_by_prog.items():
                if programmes[p_code].department_id == depts[dcode].id:
                    for curr in curr_list:
                        FacultySubjectAssignment.objects.get_or_create(
                            faculty=fac, curriculum=curr, defaults={"is_active": True}
                        )

        # 7. Sample Students (UG & PG across departments, admitted before April 2025)
        sample_students = [
            ("STU20240001", "24BSCCS001", "ADM20240001", "Aravind", "Kumar", "aravind.kumar@student.college.edu", "MALE", "BSC-CS", 1, "ACTIVE"),
            ("STU20240002", "24BCA002", "ADM20240002", "Divya", "Lakshmi", "divya.lakshmi@student.college.edu", "FEMALE", "BCA", 1, "ACTIVE"),
            ("STU20240003", "24BSCIT003", "ADM20240003", "Pranav", "Nair", "pranav.nair@student.college.edu", "MALE", "BSC-IT", 1, "ACTIVE"),
            ("STU20240004", "24BSCDS004", "ADM20240004", "Sneha", "Menon", "sneha.menon@student.college.edu", "FEMALE", "BSC-DS", 1, "ACTIVE"),
            ("STU20240005", "24BSCAI005", "ADM20240005", "Vikram", "Sundar", "vikram.sundar@student.college.edu", "MALE", "BSC-AI", 1, "ACTIVE"),
            ("STU20240006", "24BCOM006", "ADM20240006", "Keerthana", "Rao", "keerthana.rao@student.college.edu", "FEMALE", "BCOM-BA", 1, "ACTIVE"),
            ("STU20240007", "24MSCCS007", "ADM20240007", "Harish", "Venkatesh", "harish.v@student.college.edu", "MALE", "MSC-CS", 1, "ACTIVE"),
            ("STU20240008", "24MCA008", "ADM20240008", "Nandhini", "Balaji", "nandhini.b@student.college.edu", "FEMALE", "MCA", 1, "ACTIVE"),
            ("STU20240009", "24MSCDS009", "ADM20240009", "Rohan", "Sharma", "rohan.sharma@student.college.edu", "MALE", "MSC-DS", 1, "ACTIVE"),
            ("STU20230010", "23MCOM010", "ADM20230010", "Priya", "Dharshini", "priya.d@student.college.edu", "FEMALE", "MCOM", 4, "GRADUATED"),
        ]

        created_students = []
        for idx, (sid, reg, adm, fn, ln, email, gender, pcode, sem, status) in enumerate(sample_students):
            prog = programmes[pcode]
            yr = year_2023 if status == "GRADUATED" else year_2024
            adm_date = date(2023, 6, 15) if status == "GRADUATED" else date(2024, 6, 15)
            user, u_created = User.objects.get_or_create(
                username=reg.lower(),
                defaults={
                    "first_name": fn,
                    "last_name": ln,
                    "email": email,
                    "role": User.Role.STUDENT,
                    "department": prog.department,
                    "is_active": True,
                },
            )
            if u_created:
                user.set_unusable_password()
                user.save(update_fields=["password"])

            student, _ = Student.objects.get_or_create(
                register_number=reg,
                defaults={
                    "user": user,
                    "student_id": sid,
                    "first_name": fn,
                    "last_name": ln,
                    "date_of_birth": date(2004, 1, 15) + timedelta(days=idx * 40),
                    "gender": gender,
                    "email": email,
                    "mobile_number": f"98400{10000 + idx:05d}",
                    "address": "12 College Road",
                    "city": "Chennai",
                    "state": "Tamil Nadu",
                    "pin_code": "600001",
                    "admission_number": adm,
                    "admission_date": adm_date,
                    "academic_year": yr,
                    "academic_level": prog.academic_level,
                    "department": prog.department,
                    "programme": prog,
                    "current_semester": sem,
                    "student_status": status,
                },
            )
            Guardian.objects.get_or_create(
                student=student,
                defaults={
                    "guardian_name": f"Parent of {fn}",
                    "relationship": Guardian.Relationship.FATHER,
                    "mobile_number": f"98401{10000 + idx:05d}",
                    "address": "12 College Road, Chennai",
                },
            )
            enr = enroll_student_in_semester(
                student=student,
                academic_year=yr,
                semester_number=sem,
            )
            if enr.enrollment_date >= date(2025, 4, 1):
                enr.enrollment_date = adm_date + timedelta(days=5)
                enr.save(update_fields=["enrollment_date", "updated_at"])
            created_students.append(student)

        # 8. Sample Attendance & Examination Results (before April 2025)
        sample_dates = [date(2025, 2, 10), date(2025, 2, 11), date(2025, 2, 12)]
        for student in created_students[:6]:
            sem1_curricula = [
                c for c in curricula_by_prog.get(student.programme.code, []) if c.semester_number == 1
            ]
            for curr in sem1_curricula:
                for d_idx, d_val in enumerate(sample_dates):
                    st_status = (
                        Attendance.Status.ABSENT
                        if (student.register_number.endswith("003") and d_idx == 1)
                        else Attendance.Status.PRESENT
                    )
                    Attendance.objects.get_or_create(
                        student=student,
                        subject=curr.subject,
                        date=d_val,
                        defaults={
                            "curriculum": curr,
                            "academic_year": year_2024,
                            "semester_number": 1,
                            "status": st_status,
                        },
                    )

        # Sample Examination for B.Sc. Computer Science Sem 1 (Feb 2025)
        bsc_cs = programmes["BSC-CS"]
        exam, _ = Examination.objects.get_or_create(
            name="Internal Assessment I - Feb 2025",
            programme=bsc_cs,
            academic_year=year_2024,
            semester_number=1,
            defaults={
                "exam_type": Examination.ExamType.INTERNAL,
                "exam_date": date(2025, 2, 18),
            },
        )
        cs_stu = created_students[0]
        for curr in [c for c in curricula_by_prog["BSC-CS"] if c.semester_number == 1]:
            m_obj, m_created = Marks.objects.get_or_create(
                examination=exam,
                student=cs_stu,
                subject=curr.subject,
                defaults={
                    "curriculum": curr,
                    "max_marks": Decimal("100.00"),
                    "marks_obtained": Decimal("84.00"),
                },
            )
            if m_created:
                grade, r_status = compute_marks_grade_and_status(m_obj)
                m_obj.grade = grade
                m_obj.result_status = r_status
                m_obj.save(update_fields=["grade", "result_status", "updated_at"])

        if not exam.is_published:
            publish_examination_results(exam)

        self.stdout.write(
            self.style.SUCCESS(
                "Seed complete: 8 departments, 10 UG programmes, 10 PG programmes, "
                "13 mandatory subjects, curriculum allocations, and sample records populated."
            )
        )
