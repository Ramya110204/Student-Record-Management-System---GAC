"""Template context processor exposing role-aware navigation and institution metadata."""

from django.conf import settings
from django.core.cache import cache

from apps.accounts.models import SystemSetting, User


def srms_context(request):
    """Inject role flags, institution info, and permission shortcuts into templates."""
    sys_settings = cache.get("srms_system_setting")
    if sys_settings is None:
        try:
            sys_settings = SystemSetting.objects.first()
            if sys_settings is not None:
                cache.set("srms_system_setting", sys_settings, timeout=300)
        except Exception:
            sys_settings = None

    institution_name = (
        sys_settings.institution_name
        if sys_settings
        else getattr(settings, "INSTITUTION_NAME", "Arts and Science College")
    )
    institution_short = (
        sys_settings.institution_short_name
        if sys_settings
        else getattr(settings, "INSTITUTION_SHORT_NAME", "SRMS")
    )
    institution_prefix = (
        institution_short.replace("SRMS", "").replace("srms", "").strip() or "GAC"
    )

    user = getattr(request, "user", None)
    is_auth = bool(user and user.is_authenticated)

    role = getattr(user, "role", None) if is_auth else None
    is_super = bool(is_auth and (user.is_superuser or role == User.Role.SUPER_ADMIN))
    is_college_admin = bool(is_auth and role == User.Role.COLLEGE_ADMIN)
    is_admin = is_super or is_college_admin
    is_hod = bool(is_auth and role == User.Role.DEPARTMENT_HEAD)
    is_faculty = bool(is_auth and role == User.Role.FACULTY)
    is_student = bool(is_auth and role == User.Role.STUDENT)

    return {
        "institution_name": institution_name,
        "institution_short_name": institution_short,
        "institution_prefix": institution_prefix,
        "system_settings": sys_settings,
        "nav_flags": {
            "is_super_admin": is_super,
            "is_college_admin": is_college_admin,
            "is_admin": is_admin,
            "is_hod": is_hod,
            "is_faculty": is_faculty,
            "is_student": is_student,
            "is_staff_role": is_admin or is_hod or is_faculty,
            "can_manage_users": is_super,
            "can_view_audit": is_super,
            "can_manage_settings": is_admin,
            "can_manage_departments": is_admin,
            "can_manage_programmes": is_admin,
            "can_manage_academics": is_admin,
            "can_manage_subjects": is_admin or is_hod,
            "can_manage_curriculum": is_admin or is_hod,
            "can_manage_students": is_admin,
            "can_view_students": is_admin or is_hod or is_faculty,
            "can_manage_faculty": is_admin,
            "can_view_faculty": is_admin or is_hod,
            "can_manage_enrollments": is_admin,
            "can_mark_attendance": is_admin or is_hod or is_faculty,
            "can_manage_exams": is_admin,
            "can_enter_marks": is_admin or is_hod or is_faculty,
            "can_publish_results": is_admin,
            "can_view_reports": is_admin or is_hod or is_faculty,
        },
    }
