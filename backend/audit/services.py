"""The only place allowed to write audit rows, and the queries the admin screen reads.

`record()` deliberately never raises. A security trail that can break a login flow would be
worse than no trail at all, so failures are swallowed and logged to the console instead.
"""
from __future__ import annotations

import logging

from django.utils import timezone

from audit.models import AuditEvent

logger = logging.getLogger(__name__)

#: Detail keys that must never reach the trail, whatever the caller passed in.
REDACTED_KEYS = (
    "password",
    "token",
    "access",
    "refresh",
    "secret",
    "key",
    "authorization",
    "cookie",
    "file",
    "content",
    "body",
    "conversation",
    "message",
    "reply",
    "answer",
    "question",
)

MAX_DETAIL_KEYS = 8


def is_sensitive_key(name: str) -> bool:
    lowered = str(name).lower()
    return any(marker in lowered for marker in REDACTED_KEYS)


def scrub(detail) -> dict:
    """Keep the audit trail factual and small: flat, bounded, credential-free."""
    if not isinstance(detail, dict):
        return {}
    clean = {}
    for key, value in detail.items():
        if is_sensitive_key(key):
            clean[str(key)] = "[redacted]"
            continue
        if isinstance(value, bool) or isinstance(value, (int, float)) or value is None:
            clean[str(key)] = value
        elif isinstance(value, str):
            clean[str(key)] = value[:120]
        else:
            clean[str(key)] = f"{type(value).__name__}:{str(value)[:60]}"
        if len(clean) >= MAX_DETAIL_KEYS:
            break
    return clean


def origin_hash(request) -> str:
    if request is None:
        return ""
    ip = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
    ip = ip or request.META.get("REMOTE_ADDR", "")
    return AuditEvent.hash_origin(ip)


def workspace_of(user) -> str:
    try:
        from accounts import services as account_services

        return account_services.workspace_for(user) if user is not None else ""
    except Exception:  # pragma: no cover - audit must not depend on accounts internals
        return ""


def record(
    action,
    *,
    actor=None,
    target=None,
    workspace=None,
    via=AuditEvent.Via.API,
    detail=None,
    request=None,
):
    """Append one audit event. Returns the row, or None if the write failed."""
    try:
        return AuditEvent.objects.create(
            actor=actor if getattr(actor, "pk", None) else None,
            actor_label=getattr(actor, "username", "") or "",
            target=target if getattr(target, "pk", None) else None,
            target_label=getattr(target, "username", "") or "",
            action=action,
            workspace=workspace if workspace is not None else workspace_of(actor),
            via=via,
            detail=scrub(detail or {}),
            origin_hash=origin_hash(request),
        )
    except Exception:  # pragma: no cover - never break the business flow for the trail
        logger.exception("audit record failed for %s", action)
        return None


def events_queryset(
    *, action="", actor_id="", target_id="", workspace="", via="", days=None, search=""
):
    qs = AuditEvent.objects.select_related("actor", "target")
    if action:
        qs = qs.filter(action=action)
    if actor_id:
        qs = qs.filter(actor_id=actor_id)
    if target_id:
        qs = qs.filter(target_id=target_id)
    if workspace:
        qs = qs.filter(workspace=workspace)
    if via:
        qs = qs.filter(via=via)
    if days:
        qs = qs.filter(created_at__gte=timezone.now() - timezone.timedelta(days=int(days)))
    if search:
        qs = qs.filter(actor_label__icontains=search) | qs.filter(target_label__icontains=search)
    return qs


def summary(days: int = 30) -> dict:
    """Platform activity for the admin dashboard - all counts, no content."""
    from django.db.models import Count

    since = timezone.now() - timezone.timedelta(days=days)
    recent = AuditEvent.objects.filter(created_at__gte=since)
    by_action = {
        row["action"]: row["n"]
        for row in recent.values("action").annotate(n=Count("id")).order_by("-n")
    }
    privileged = recent.filter(
        action__in=[
            AuditEvent.Action.ROLE_GRANTED,
            AuditEvent.Action.ROLE_REVOKED,
            AuditEvent.Action.WORKSPACE_DENIED,
        ]
    )
    return {
        "window_days": days,
        "events": recent.count(),
        "sign_ins": by_action.get(AuditEvent.Action.LOGIN, 0),
        "failed_sign_ins": by_action.get(AuditEvent.Action.LOGIN_FAILED, 0),
        "workspace_denied": by_action.get(AuditEvent.Action.WORKSPACE_DENIED, 0),
        "role_grants": by_action.get(AuditEvent.Action.ROLE_GRANTED, 0),
        "role_revokes": by_action.get(AuditEvent.Action.ROLE_REVOKED, 0),
        # Counted from the trail this screen lists: `reports.ReportRun` never records an
        # administrator export, so reading it here showed 0 above a list of real export rows.
        "report_exports": by_action.get(AuditEvent.Action.REPORT_EXPORTED, 0),
        "privileged_actions": privileged.count(),
        "by_action": by_action,
        "last_event_at": recent.order_by("-created_at").values_list("created_at", flat=True).first(),
    }


#: Django records every change made in its own admin site already. Rather than invent a
#: second catalogue log, the admin dashboard reads that table - and withholds the change
#: text for models whose rows carry a person's words.
PRIVATE_CONTENT_MODELS = {
    "ticketmessage",
    "consultation",
    "message",
    "conversation",
    "communitypost",
    "communityreply",
}


def admin_log(limit: int = 100, *, search: str = ""):
    from django.contrib.admin.models import LogEntry
    from django.db.models import Q

    qs = LogEntry.objects.select_related("user", "content_type").order_by("-action_time")
    if search:
        qs = qs.filter(Q(object_repr__icontains=search) | Q(user__username__icontains=search))
    rows = []
    for entry in qs[:limit]:
        model = entry.content_type.model if entry.content_type else ""
        rows.append(
            {
                "id": entry.pk,
                "action_time": entry.action_time,
                "user": entry.user.username if entry.user else "",
                "app_label": entry.content_type.app_label if entry.content_type else "",
                "model": model,
                "object_repr": entry.object_repr[:200],
                "action": entry.get_action_flag_display(),
                "change_message": (
                    "[content withheld]" if model in PRIVATE_CONTENT_MODELS else entry.change_message[:300]
                ),
            }
        )
    return rows
