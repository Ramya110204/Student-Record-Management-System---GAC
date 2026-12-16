from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.accounts.forms import (
    AdminResetPasswordForm,
    SRMSLoginForm,
    SRMSPasswordChangeForm,
    SystemSettingForm,
    UserCreateForm,
    UserUpdateForm,
)
from apps.accounts.models import SystemSetting, User
from apps.accounts.permissions import ADMIN_ROLES, role_required
from apps.audit.middleware import get_client_ip
from apps.audit.models import AuditLog
from apps.audit.services import log_audit_event

PORTAL_CONFIG = {
    "general": {
        "title": "SRMS Sign In",
        "subtitle": "Centralized Student Record Management Portal",
        "badge": "Unified Portal",
        "allowed_roles": None,
    },
    "admin": {
        "title": "Administrator Portal",
        "subtitle": "Sign in as Super Admin, College Admin, or Department Head",
        "badge": "Administration",
        "allowed_roles": (
            User.Role.SUPER_ADMIN,
            User.Role.COLLEGE_ADMIN,
            User.Role.DEPARTMENT_HEAD,
        ),
    },
    "faculty": {
        "title": "Staff Portal",
        "subtitle": "Sign in to manage attendance, internal marks, and assigned classes",
        "badge": "Staff",
        "allowed_roles": (User.Role.FACULTY,),
    },
    "student": {
        "title": "Student Portal",
        "subtitle": "Sign in to view your profile, attendance, and published results",
        "badge": "Student",
        "allowed_roles": (User.Role.STUDENT,),
    },
}


def _rate_limit_key(ip_address: str, username: str) -> str:
    safe_user = (username or "").strip().lower()
    return f"login_attempts:{ip_address}:{safe_user}"


def _is_rate_limited(ip_address: str, username: str) -> bool:
    key = _rate_limit_key(ip_address, username)
    attempts = cache.get(key, 0)
    return attempts >= getattr(settings, "LOGIN_RATE_LIMIT_ATTEMPTS", 5)


def _record_failed_attempt(ip_address: str, username: str) -> int:
    key = _rate_limit_key(ip_address, username)
    window = getattr(settings, "LOGIN_RATE_LIMIT_WINDOW_SECONDS", 300)
    attempts = cache.get(key, 0) + 1
    cache.set(key, attempts, timeout=window)
    return attempts


def _clear_failed_attempts(ip_address: str, username: str) -> None:
    cache.delete(_rate_limit_key(ip_address, username))


def login_view(request, portal: str = "general"):
    """Centralized login view with portal branding and brute-force rate limiting."""
    if request.user.is_authenticated:
        return redirect("reports:dashboard")

    portal_info = PORTAL_CONFIG.get(portal, PORTAL_CONFIG["general"])
    form = SRMSLoginForm(request, data=request.POST or None)
    ip_address = get_client_ip(request) or "unknown"

    if request.method == "POST":
        username_input = request.POST.get("username", "").strip()
        if _is_rate_limited(ip_address, username_input):
            messages.error(
                request,
                "Too many failed login attempts. Please wait a few minutes and try again.",
            )
            log_audit_event(
                action=AuditLog.Action.LOGIN_FAILED,
                model_name="User",
                actor_username=username_input,
                object_repr=f"Rate-limited login attempt ({portal})",
                request=request,
            )
            return render(
                request,
                "authentication/login.html",
                {"form": form, "portal": portal, "portal_info": portal_info},
                status=429,
            )

        if form.is_valid():
            user = form.get_user()
            allowed_roles = portal_info["allowed_roles"]
            if allowed_roles and not user.is_superuser and user.role not in allowed_roles:
                _record_failed_attempt(ip_address, username_input)
                messages.error(
                    request,
                    f"This account does not belong to the {portal_info['title']}. Please use the appropriate portal.",
                )
                log_audit_event(
                    action=AuditLog.Action.LOGIN_FAILED,
                    model_name="User",
                    actor_username=username_input,
                    object_repr=f"Portal mismatch ({portal})",
                    request=request,
                )
            else:
                _clear_failed_attempts(ip_address, username_input)
                login(request, user)
                if form.cleaned_data.get("remember_me"):
                    request.session.set_expiry(settings.SESSION_COOKIE_AGE)
                else:
                    request.session.set_expiry(0)
                log_audit_event(
                    action=AuditLog.Action.LOGIN,
                    model_name="User",
                    object_id=str(user.pk),
                    object_repr=str(user),
                    actor=user,
                    request=request,
                )
                next_url = request.POST.get("next") or request.GET.get("next")
                if next_url and url_has_allowed_host_and_scheme(
                    next_url,
                    allowed_hosts={request.get_host()},
                    require_https=request.is_secure(),
                ):
                    return redirect(next_url)
                return redirect("reports:dashboard")
        else:
            _record_failed_attempt(ip_address, username_input)
            log_audit_event(
                action=AuditLog.Action.LOGIN_FAILED,
                model_name="User",
                actor_username=username_input,
                object_repr=f"Invalid credentials ({portal})",
                request=request,
            )

    return render(
        request,
        "authentication/login.html",
        {
            "form": form,
            "portal": portal,
            "portal_info": portal_info,
            "next": request.GET.get("next", ""),
        },
    )


@require_POST
def logout_view(request):
    """Log out the current user and record an audit event."""
    if request.user.is_authenticated:
        log_audit_event(
            action=AuditLog.Action.LOGOUT,
            model_name="User",
            object_id=str(request.user.pk),
            object_repr=str(request.user),
            actor=request.user,
            request=request,
        )
        logout(request)
    messages.info(request, "You have been signed out safely.")
    return redirect("accounts:login")


@login_required
def profile_view(request):
    """Allow the signed-in user to view their account details and change password."""
    password_form = SRMSPasswordChangeForm(user=request.user, data=request.POST or None)
    if request.method == "POST":
        if password_form.is_valid():
            user = password_form.save()
            user.must_change_password = False
            user.save(update_fields=["must_change_password", "updated_at"])
            update_session_auth_hash(request, user)
            log_audit_event(
                action=AuditLog.Action.PASSWORD_RESET,
                model_name="User",
                object_id=str(user.pk),
                object_repr=str(user),
                request=request,
            )
            messages.success(request, "Your password has been updated.")
            return redirect("accounts:profile")

    return render(
        request,
        "authentication/profile.html",
        {"password_form": password_form},
    )


@role_required(User.Role.SUPER_ADMIN)
def user_list(request):
    """List and filter SRMS user accounts (Super Administrator only)."""
    users = User.objects.select_related("department").all()
    query = request.GET.get("q", "").strip()
    role = request.GET.get("role", "").strip()
    status = request.GET.get("status", "").strip()

    if query:
        users = users.filter(
            Q(username__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(email__icontains=query)
        )
    if role:
        users = users.filter(role=role)
    if status == "active":
        users = users.filter(is_active=True)
    elif status == "inactive":
        users = users.filter(is_active=False)

    paginator = Paginator(users, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "authentication/user_list.html",
        {
            "page_obj": page_obj,
            "role_choices": User.Role.choices,
            "filters": {"q": query, "role": role, "status": status},
        },
    )


@role_required(User.Role.SUPER_ADMIN)
def user_create(request):
    """Create a new user account."""
    form = UserCreateForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        log_audit_event(
            action=AuditLog.Action.CREATE,
            model_name="User",
            object_id=str(user.pk),
            object_repr=str(user),
            request=request,
        )
        messages.success(request, f"User '{user.username}' created successfully.")
        return redirect("accounts:user_list")
    return render(
        request,
        "authentication/user_form.html",
        {"form": form, "title": "Create User", "is_edit": False},
    )


@role_required(User.Role.SUPER_ADMIN)
def user_edit(request, pk: int):
    """Update an existing user account."""
    target_user = get_object_or_404(User, pk=pk)
    form = UserUpdateForm(request.POST or None, instance=target_user)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            model_name="User",
            object_id=str(user.pk),
            object_repr=str(user),
            request=request,
        )
        messages.success(request, f"User '{user.username}' updated successfully.")
        return redirect("accounts:user_list")
    return render(
        request,
        "authentication/user_form.html",
        {"form": form, "title": f"Edit User: {target_user.username}", "is_edit": True, "target_user": target_user},
    )


@role_required(User.Role.SUPER_ADMIN)
def user_reset_password(request, pk: int):
    """Allow Super Administrator to reset a user's password."""
    target_user = get_object_or_404(User, pk=pk)
    form = AdminResetPasswordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        target_user.set_password(form.cleaned_data["new_password1"])
        target_user.must_change_password = True
        target_user.save(update_fields=["password", "must_change_password", "updated_at"])
        log_audit_event(
            action=AuditLog.Action.PASSWORD_RESET,
            model_name="User",
            object_id=str(target_user.pk),
            object_repr=f"Admin password reset for {target_user.username}",
            request=request,
        )
        messages.success(request, f"Password reset for '{target_user.username}'.")
        return redirect("accounts:user_list")
    return render(
        request,
        "authentication/user_reset_password.html",
        {"form": form, "target_user": target_user},
    )


@role_required(*ADMIN_ROLES)
def settings_view(request):
    """Manage institution-wide academic and system settings."""
    setting_obj = SystemSetting.get_solo()
    form = SystemSettingForm(request.POST or None, instance=setting_obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        log_audit_event(
            action=AuditLog.Action.UPDATE,
            model_name="SystemSetting",
            object_id=str(setting_obj.pk),
            object_repr=str(setting_obj),
            request=request,
        )
        messages.success(request, "System settings saved successfully.")
        return redirect("accounts:settings")
    return render(
        request,
        "authentication/settings.html",
        {"form": form, "setting_obj": setting_obj},
    )
