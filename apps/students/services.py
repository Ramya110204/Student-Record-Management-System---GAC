"""Business logic services for student registration, enrolment, progression, and access checks."""

from django.db import transaction
from django.db.models import Q

from apps.accounts.models import SystemSetting, User
from apps.academics.models import AcademicYear, Semester
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event
from apps.curriculum.models import Curriculum
from apps.students.models import Student, StudentEnrollment, SubjectEnrollment


def generate_student_identifiers(programme, academic_year) -> dict[str, str]:
    """Generate unique student_id, register_number, and admission_number."""
    year_prefix = (academic_year.name[:4] if academic_year else "2026")
    short_year = year_prefix[-2:]
    sys_setting = SystemSetting.objects.first()
    prefix = sys_setting.register_number_prefix if sys_setting else "REG"

    prog_code = "".join(ch for ch in programme.code.upper() if ch.isalnum())[:6]

    seq = Student.objects.count() + 1
    while True:
        student_id = f"STU{year_prefix}{seq:04d}"
        admission_number = f"ADM{year_prefix}{seq:04d}"
        register_number = f"{short_year}{prog_code}{seq:03d}"
        if prefix and prefix != "REG":
            register_number = f"{prefix}{short_year}{prog_code}{seq:03d}"
        exists = Student.objects.filter(
            Q(student_id=student_id)
            | Q(register_number=register_number)
            | Q(admission_number=admission_number)
        ).exists()
        if not exists:
            return {
                "student_id": student_id,
                "register_number": register_number,
                "admission_number": admission_number,
            }
        seq += 1


@transaction.atomic
def enroll_student_in_semester(
    *,
    student: Student,
    academic_year: AcademicYear,
    semester_number: int,
    semester: Semester | None = None,
    actor=None,
    request=None,
) -> StudentEnrollment:
    """Enroll a student in a semester and auto-assign matching active curriculum subjects."""
    if semester is None:
        semester = Semester.objects.filter(
            academic_year=academic_year,
            semester_number=semester_number,
            academic_level__in=[student.academic_level, Semester.LevelScope.ALL],
            is_active=True,
        ).first()

    desired_status = (
        StudentEnrollment.Status.COMPLETED
        if student.student_status == Student.StudentStatus.GRADUATED
        else StudentEnrollment.Status.ENROLLED
    )
    enrollment, created = StudentEnrollment.objects.get_or_create(
        student=student,
        programme=student.programme,
        academic_year=academic_year,
        semester_number=semester_number,
        defaults={
            "semester": semester,
            "status": desired_status,
        },
    )
    if not created:
        update_fields = []
        if enrollment.semester_id is None and semester is not None:
            enrollment.semester = semester
            update_fields.append("semester")
        if (
            student.student_status == Student.StudentStatus.GRADUATED
            and enrollment.status == StudentEnrollment.Status.ENROLLED
        ):
            enrollment.status = StudentEnrollment.Status.COMPLETED
            update_fields.append("status")
        if update_fields:
            enrollment.save(update_fields=update_fields)

    subj_status = (
        SubjectEnrollment.Status.COMPLETED
        if student.student_status == Student.StudentStatus.GRADUATED
        else SubjectEnrollment.Status.ACTIVE
    )
    curriculum_qs = Curriculum.objects.filter(
        programme=student.programme,
        academic_year=academic_year,
        semester_number=semester_number,
        is_active=True,
    )
    for item in curriculum_qs:
        SubjectEnrollment.objects.get_or_create(
            student_enrollment=enrollment,
            student=student,
            curriculum=item,
            defaults={"status": subj_status},
        )

    if student.current_semester != semester_number:
        student.current_semester = semester_number
        student.save(update_fields=["current_semester", "updated_at"])

    if created:
        log_audit_event(
            action=AuditLog.Action.ENROLL,
            model_name="StudentEnrollment",
            object_id=str(enrollment.pk),
            object_repr=str(enrollment),
            actor=actor,
            request=request,
        )
    return enrollment


@transaction.atomic
def promote_student_semester(
    *,
    student: Student,
    target_academic_year: AcademicYear,
    actor=None,
    request=None,
) -> dict:
    """Promote a student to the next semester or mark as Graduated upon completing final semester."""
    current_sem = student.current_semester
    StudentEnrollment.objects.filter(
        student=student,
        programme=student.programme,
        semester_number=current_sem,
        status=StudentEnrollment.Status.ENROLLED,
    ).update(status=StudentEnrollment.Status.PROMOTED)

    SubjectEnrollment.objects.filter(
        student=student,
        curriculum__semester_number=current_sem,
        status=SubjectEnrollment.Status.ACTIVE,
    ).update(status=SubjectEnrollment.Status.COMPLETED)

    if current_sem >= student.programme.total_semesters:
        student.student_status = Student.StudentStatus.GRADUATED
        if not student.graduation_year:
            student.graduation_year = student.effective_graduation_year
        student.save(update_fields=["student_status", "graduation_year", "updated_at"])
        StudentEnrollment.objects.filter(
            student=student,
            programme=student.programme,
            semester_number=current_sem,
        ).update(status=StudentEnrollment.Status.COMPLETED)
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            model_name="Student",
            object_id=str(student.pk),
            object_repr=f"Graduated: {student.register_number}",
            actor=actor,
            request=request,
        )
        return {"graduated": True, "new_semester": current_sem}

    next_sem = current_sem + 1
    student.current_semester = next_sem
    student.academic_year = target_academic_year
    student.save(update_fields=["current_semester", "academic_year", "updated_at"])

    enrollment = enroll_student_in_semester(
        student=student,
        academic_year=target_academic_year,
        semester_number=next_sem,
        actor=actor,
        request=request,
    )
    return {"graduated": False, "new_semester": next_sem, "enrollment": enrollment}


def get_scoped_students_queryset(user: User):
    """Return a Student queryset filtered according to the logged-in user's role."""
    qs = Student.objects.filter(is_deleted=False).select_related(
        "department",
        "programme",
        "academic_year",
        "user",
    )
    if user.is_superuser or user.is_admin_level:
        return qs
    if user.is_department_head:
        if user.department_id:
            return qs.filter(department_id=user.department_id)
        return qs.none()
    if user.is_faculty:
        faculty = getattr(user, "faculty_profile", None)
        if not faculty:
            return qs.none()
        assigned_curricula = faculty.subject_assignments.filter(is_active=True).values_list(
            "curriculum_id", flat=True
        )
        return qs.filter(
            Q(subject_enrollments__curriculum_id__in=assigned_curricula)
            | Q(department_id=faculty.department_id)
        ).distinct()
    if user.is_student:
        return qs.filter(user_id=user.id)
    return qs.none()


def can_user_access_student(user: User, student: Student) -> bool:
    """Verify whether the given user is authorized to view this student record."""
    return get_scoped_students_queryset(user).filter(pk=student.pk).exists()
