"""Audit logging service helpers."""

from apps.audit.middleware import get_client_ip, get_current_request
from apps.audit.models import AuditLog


def log_audit_event(
    *,
    action: str,
    model_name: str,
    object_id: str = "",
    object_repr: str = "",
    changes: dict | None = None,
    actor=None,
    actor_username: str = "",
    request=None,
) -> AuditLog:
    """Create a persistent AuditLog entry with optional request context."""
    req = request or get_current_request()
    resolved_actor = actor
    if resolved_actor is None and req is not None and getattr(req, "user", None) and req.user.is_authenticated:
        resolved_actor = req.user

    username = actor_username or (resolved_actor.username if resolved_actor else "")
    ip_address = get_client_ip(req)
    user_agent = (req.META.get("HTTP_USER_AGENT", "")[:500]) if req is not None else ""

    return AuditLog.objects.create(
        actor=resolved_actor,
        actor_username=username,
        action=action,
        model_name=model_name,
        object_id=str(object_id) if object_id is not None else "",
        object_repr=str(object_repr)[:255],
        changes=changes or {},
        ip_address=ip_address,
        user_agent=user_agent,
    )
