"""Role-based access control decorators, mixins, and DRF permission classes."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission

from apps.accounts.models import User


def user_has_role(user, allowed_roles) -> bool:
    """Check whether an authenticated user possesses one of the allowed roles."""
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.role in allowed_roles


def role_required(*allowed_roles):
    """Decorator enforcing that the logged-in user holds one of the allowed roles."""

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not user_has_role(request.user, allowed_roles):
                raise PermissionDenied("You do not have permission to access this resource.")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


class RoleRequiredMixin(LoginRequiredMixin):
    """CBV mixin enforcing role-based access control."""

    allowed_roles: tuple[str, ...] = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if self.allowed_roles and not user_has_role(request.user, self.allowed_roles):
            raise PermissionDenied("You do not have permission to access this resource.")
        return super().dispatch(request, *args, **kwargs)


ADMIN_ROLES = (User.Role.SUPER_ADMIN, User.Role.COLLEGE_ADMIN)
FACULTY_AND_ADMIN_ROLES = (
    User.Role.SUPER_ADMIN,
    User.Role.COLLEGE_ADMIN,
    User.Role.FACULTY,
)
HOD_AND_ADMIN_ROLES = (
    User.Role.SUPER_ADMIN,
    User.Role.COLLEGE_ADMIN,
    User.Role.DEPARTMENT_HEAD,
)
STAFF_ROLES = (
    User.Role.SUPER_ADMIN,
    User.Role.COLLEGE_ADMIN,
    User.Role.DEPARTMENT_HEAD,
    User.Role.FACULTY,
)


class HasRolePermission(BasePermission):
    """DRF permission class checking `view.allowed_roles`."""

    def has_permission(self, request, view):
        allowed = getattr(view, "allowed_roles", None)
        if not request.user or not request.user.is_authenticated:
            return False
        if not allowed:
            return True
        return user_has_role(request.user, allowed)


class IsAdminLevel(BasePermission):
    """DRF permission allowing Super Administrators and College Administrators."""

    def has_permission(self, request, view):
        return user_has_role(request.user, ADMIN_ROLES)


class IsStaffMember(BasePermission):
    """DRF permission allowing any non-student staff role."""

    def has_permission(self, request, view):
        return user_has_role(request.user, STAFF_ROLES)
