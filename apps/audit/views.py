from datetime import date as dt_date
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render

from apps.accounts.permissions import role_required
from apps.accounts.models import User
from apps.audit.models import AuditLog


@role_required(User.Role.SUPER_ADMIN)
def audit_log_list(request):
    """Display searchable, filterable immutable audit logs for Super Administrators."""
    logs = AuditLog.objects.select_related("actor").all()

    query = request.GET.get("q", "").strip()
    action = request.GET.get("action", "").strip()
    model_name = request.GET.get("model_name", "").strip()
    date_from = request.GET.get("date_from", "").strip()
    date_to = request.GET.get("date_to", "").strip()

    if query:
        logs = logs.filter(
            Q(actor_username__icontains=query)
            | Q(object_repr__icontains=query)
            | Q(model_name__icontains=query)
            | Q(ip_address__icontains=query)
        )
    if action:
        logs = logs.filter(action=action)
    if model_name:
        logs = logs.filter(model_name__iexact=model_name)
    if date_from:
        try:
            logs = logs.filter(created_at__date__gte=dt_date.fromisoformat(date_from))
        except ValueError:
            date_from = ""
    if date_to:
        try:
            logs = logs.filter(created_at__date__lte=dt_date.fromisoformat(date_to))
        except ValueError:
            date_to = ""

    paginator = Paginator(logs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    distinct_models = (
        AuditLog.objects.order_by("model_name")
        .values_list("model_name", flat=True)
        .distinct()
    )

    return render(
        request,
        "audit/audit_log_list.html",
        {
            "page_obj": page_obj,
            "action_choices": AuditLog.Action.choices,
            "distinct_models": distinct_models,
            "filters": {
                "q": query,
                "action": action,
                "model_name": model_name,
                "date_from": date_from,
                "date_to": date_to,
            },
        },
    )
