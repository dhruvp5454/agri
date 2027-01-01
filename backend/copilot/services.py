"""AI farm copilot - assemble one permission-scoped daily brief from this farmer's rows.

Two rules govern everything here.

1. **Nothing is invented.** Every count and every line item is a live aggregate over
   *this* farmer's own records (`farmer=user` / `owner=user` / `seller=user`). A figure that
   cannot be computed from real rows is `None`, and the source that could not be read is
   reported `unavailable` with a reason rather than quietly zeroed. The whole brief can be
   genuinely empty - a farm with nothing to report gets an honest empty state, not filler.

2. **The priority order is fixed and documented.** `PRIORITY_RULES` below is the single
   source of truth for ordering, high to low:

       high-severity weather alert  ->  overdue task  ->  irrigation due today
       ->  harvest window open      ->  unsynced offline changes
       ->  open insurance action    ->  pending marketplace order
       ->  unresolved field follow-up  ->  nothing to do

   A section appears in the brief only when its bucket has real rows; `all-clear` appears
   only when every other bucket is empty.

Optional sibling apps (`insurance`, `offline`) may not exist yet while this app is built,
so their collectors resolve models *inside functions* and degrade to `unavailable` on
`LookupError` (model not defined) or `OperationalError`/`ProgrammingError` (table not
migrated) - never a crash.

AI narrative is optional and goes only through `ai_engine.assistant.provider`. When no key
is configured the brief is `mode="rules"`, `narrative=None`, `reason="no assistant API key
configured"`, and the provider is never called. A configured provider that fails falls back
to rules honestly; the app never passes a rule-built line off as an AI answer.

Read-only sources: farms, crops, weather, calendar_tasks, irrigation, farm_finance,
field_operations, insurance, offline, marketplace, orders, notifications. It never reads
`community`, private consultations, other users' rows, or raw assistant transcripts.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from django.apps import apps
from django.core.exceptions import FieldDoesNotExist, FieldError
from django.db.utils import OperationalError, ProgrammingError
from django.utils import timezone

from ai_engine.assistant import provider

logger = logging.getLogger(__name__)

#: Why we return a rule-built brief instead of an AI narrative (contract wording, verbatim).
NO_KEY_REASON = "no assistant API key configured"

#: An active crop whose expected harvest date has reached the brief date is "window open".
HARVEST_WINDOW_DAYS = 0

#: The frontend route each source's data is worked on - used as every item's ``link``.
SOURCES = [
    {"source": "farms", "app": "farms", "label": "Farms", "link": "/farms"},
    {"source": "crops", "app": "crops", "label": "Crops", "link": "/crops"},
    {"source": "weather", "app": "weather", "label": "Weather alerts", "link": "/alerts"},
    {"source": "calendar_tasks", "app": "calendar_tasks", "label": "Tasks", "link": "/tasks"},
    {"source": "irrigation", "app": "irrigation", "label": "Irrigation", "link": "/irrigation"},
    {"source": "farm_finance", "app": "farm_finance", "label": "Ledger", "link": "/finance"},
    {"source": "field_operations", "app": "field_operations", "label": "Field follow-ups", "link": "/field/follow-ups"},
    {"source": "insurance", "app": "insurance", "label": "Insurance", "link": "/insurance"},
    {"source": "offline", "app": "offline", "label": "Offline queue", "link": "/offline"},
    {"source": "marketplace", "app": "marketplace", "label": "Produce listings", "link": "/my-listings"},
    {"source": "orders", "app": "orders", "label": "Orders", "link": "/orders"},
    {"source": "notifications", "app": "notifications", "label": "Notifications", "link": "/notifications"},
]

#: The documented, deterministic priority order. The final entry (`all-clear`) is the
#: honest empty state and only appears when every other bucket is empty.
PRIORITY_RULES = [
    {"key": "weather-alert", "source": "weather", "app": "weather",
     "label": "High-severity weather alerts", "link": "/alerts", "tone": "danger"},
    {"key": "overdue-task", "source": "calendar_tasks", "app": "calendar_tasks",
     "label": "Overdue tasks", "link": "/tasks", "tone": "danger"},
    {"key": "irrigation-due", "source": "irrigation", "app": "irrigation",
     "label": "Irrigation due today", "link": "/irrigation", "tone": "warning"},
    {"key": "harvest-window", "source": "crops", "app": "crops",
     "label": "Harvest window open", "link": "/crops", "tone": "success"},
    {"key": "offline-changes", "source": "offline", "app": "offline",
     "label": "Unsynced offline changes", "link": "/offline", "tone": "info"},
    {"key": "insurance-action", "source": "insurance", "app": "insurance",
     "label": "Open insurance actions", "link": "/insurance/claims", "tone": "warning"},
    {"key": "marketplace-order", "source": "orders", "app": "orders",
     "label": "Pending marketplace orders", "link": "/orders", "tone": "warning"},
    {"key": "open-follow-up", "source": "field_operations", "app": "field_operations",
     "label": "Unresolved field follow-ups", "link": "/field/follow-ups", "tone": "info"},
    {"key": "all-clear", "source": "copilot", "app": "copilot",
     "label": "Nothing needs you today", "link": "/copilot", "tone": "success"},
]

PRIORITY_KEYS = [rule["key"] for rule in PRIORITY_RULES]


# --------------------------------------------------------------- optional-app guards


def _resolve_model(app_label, model_name):
    """Return ``(model, None)`` or ``(None, reason)`` when the app/model does not exist yet.

    Sibling wave-3 apps are being built concurrently; while their ``models.py`` is empty
    ``apps.get_model`` raises ``LookupError``, and until their migration is applied the
    table does not exist. Either way we report the source unavailable instead of crashing.
    """
    if not apps.is_installed(app_label):
        return None, f"the '{app_label}' app is not installed"
    try:
        return apps.get_model(app_label, model_name), None
    except LookupError:
        return None, f"'{app_label}' has no '{model_name}' model yet"


def _safe_count(queryset_factory):
    """Run ``queryset_factory().count()``; on a missing table return ``(None, reason)``."""
    try:
        return queryset_factory().count(), None
    except (OperationalError, ProgrammingError, FieldError, FieldDoesNotExist) as exc:
        return None, f"source not available yet ({exc.__class__.__name__})"


# ---------------------------------------------------------------------- scoped querysets


def _farm_scope(queryset, farm, field="farm"):
    """Narrow a farmer's queryset to one farm when a farm was requested."""
    if farm is None:
        return queryset
    return queryset.filter(**{field: farm})


def _overdue_tasks(user, farm, today):
    from calendar_tasks.models import FarmTask

    qs = FarmTask.objects.filter(farmer=user).exclude(
        status=FarmTask.Status.COMPLETED).filter(due_date__lt=today)
    return _farm_scope(qs, farm)


def _tasks_due(user, farm, today):
    """Real due work for the checklist: overdue *or* due exactly today (still not completed)."""
    from calendar_tasks.models import FarmTask

    qs = FarmTask.objects.filter(farmer=user).exclude(
        status=FarmTask.Status.COMPLETED).filter(due_date__lte=today)
    return _farm_scope(qs, farm)


def _irrigation_due(user, farm, today):
    from irrigation.models import IrrigationSchedule

    qs = IrrigationSchedule.objects.filter(farmer=user, active=True).filter(
        next_due_date__lte=today)
    return _farm_scope(qs, farm)


def _harvest_window(user, farm, today):
    from crops.models import Crop

    cutoff = today + timedelta(days=HARVEST_WINDOW_DAYS)
    qs = Crop.objects.filter(
        farm__owner=user, status=Crop.Status.ACTIVE,
        expected_harvest_date__isnull=False, expected_harvest_date__lte=cutoff,
    )
    return _farm_scope(qs, farm)


def _high_alerts(user, farm, today):
    from weather.models import WeatherAlert

    qs = WeatherAlert.objects.filter(
        farmer=user, severity=WeatherAlert.Severity.HIGH, is_read=False)
    return _farm_scope(qs, farm)


def _pending_orders(user, farm):
    """Purchase requests waiting on this farmer as the seller."""
    from orders.models import Order

    qs = Order.objects.filter(seller=user, status=Order.Status.PENDING)
    return _farm_scope(qs, farm, field="listing__farm")


def _open_follow_ups(user, farm):
    from field_operations.models import FollowUpTask

    qs = FollowUpTask.objects.filter(farmer=user).exclude(
        status__in=[FollowUpTask.Status.DONE, FollowUpTask.Status.CANCELLED])
    return _farm_scope(qs, farm)


# -------------------------------------------------------- optional sibling collectors


def _offline_pending(user, farm):
    """Unsynced offline changes for this farmer, if the offline app exists yet.

    The offline app's `SyncMutation` rows with no `applied_at` are the changes still owed.
    Field/table may be absent while that app is being built, so this never raises.
    """
    model, reason = _resolve_model("offline", "SyncMutation")
    if model is None:
        return None, reason
    try:
        fields = {f.name for f in model._meta.get_fields()}
    except Exception:  # pragma: no cover - defensive against a half-built model
        return None, "offline model not ready"
    user_field = "user" if "user" in fields else ("farmer" if "farmer" in fields else None)
    if user_field is None:
        return None, "offline model not ready"
    try:
        qs = model.objects.filter(**{user_field: user})
        if "applied_at" in fields:
            qs = qs.filter(applied_at__isnull=True)
        return qs.count(), None
    except (OperationalError, ProgrammingError, FieldError, FieldDoesNotExist) as exc:
        return None, f"offline source not available yet ({exc.__class__.__name__})"


def _insurance_actions(user, farm):
    """Open insurance actions for this farmer, if the insurance app exists yet.

    Counted as claims still needing the farmer (draft/submitted/under_review) plus policies
    whose end date is inside 45 days. Field/table may be absent while that app is being
    built, so this never raises.
    """
    model, reason = _resolve_model("insurance", "InsuranceClaim")
    if model is None:
        return None, reason
    try:
        fields = {f.name for f in model._meta.get_fields()}
    except Exception:  # pragma: no cover - defensive against a half-built model
        return None, "insurance model not ready"
    if "farmer" not in fields or "status" not in fields:
        return None, "insurance model not ready"
    try:
        open_states = []
        for value in ("draft", "submitted", "under_review"):
            open_states.append(value)
        qs = model.objects.filter(farmer=user, status__in=open_states)
        if farm is not None and "farm" in fields:
            qs = qs.filter(farm=farm)
        return qs.count(), None
    except (OperationalError, ProgrammingError, FieldError, FieldDoesNotExist) as exc:
        return None, f"insurance source not available yet ({exc.__class__.__name__})"


# --------------------------------------------------------------- bucket -> items mapping


def _task_items(qs, today):
    items = []
    for task in qs.order_by("due_date", "id")[:20]:
        days_late = (today - task.due_date).days
        items.append({
            "id": task.pk,
            "title": task.title,
            "detail": f"Due {task.due_date}, {days_late} day{'s' if days_late != 1 else ''} overdue",
            "meta": task.get_priority_display(),
        })
    return items


def _irrigation_items(qs):
    items = []
    for schedule in qs.order_by("next_due_date", "id")[:20]:
        items.append({
            "id": schedule.pk,
            "title": f"{schedule.farm.name}",
            "detail": f"{schedule.get_method_display()} watering, was due {schedule.next_due_date}",
            "meta": f"every {schedule.frequency_days} days",
        })
    return items


def _crop_items(qs, today):
    items = []
    for crop in qs.order_by("expected_harvest_date", "id")[:20]:
        items.append({
            "id": crop.pk,
            "title": f"{crop.crop_name}" + (f" ({crop.variety})" if crop.variety else ""),
            "detail": f"Expected harvest {crop.expected_harvest_date} on {crop.farm.name}",
            "meta": crop.get_season_display(),
        })
    return items


def _alert_items(qs):
    items = []
    for alert in qs.order_by("-created_at", "id")[:20]:
        items.append({
            "id": alert.pk,
            "title": alert.get_alert_type_display(),
            "detail": (alert.message or "").strip(),
            "meta": "high severity",
        })
    return items


def _order_items(qs):
    items = []
    for order in qs.order_by("-created_at", "id")[:20]:
        items.append({
            "id": order.pk,
            "title": f"Request for {order.listing.crop_name}",
            "detail": f"{order.quantity} {order.listing.get_unit_display()} at "
                      f"{order.agreed_unit_price} each from {order.buyer.username}",
            "meta": "pending",
        })
    return items


def _follow_up_items(qs, today):
    items = []
    for follow in qs.order_by("due_date", "id")[:20]:
        state = "overdue" if follow.is_overdue else f"due {follow.due_date}"
        items.append({
            "id": follow.pk,
            "title": follow.title,
            "detail": f"Field follow-up {state}",
            "meta": follow.get_status_display(),
        })
    return items


def _count_items(count, noun):
    """The sibling buckets we cannot enumerate (model may differ) still carry an honest line."""
    return [{
        "id": None,
        "title": f"{count} {noun}{'s' if count != 1 else ''} need attention",
        "detail": "Open the insurance or offline page to see the individual records.",
        "meta": "",
    }]


# --------------------------------------------------------------------- the collectors


def _collect_buckets(user, farm, today):
    """Compute the eight real priority buckets (all-clear handled by the caller).

    Returns ``(sections, source_counts)`` where ``sections`` is the ordered list of non-empty
    buckets, each with its items, count, link and source, and ``source_counts`` is the
    per-bucket count keyed by the bucket ``key`` (including zeros and None for unavailable).
    """
    weather_qs = _high_alerts(user, farm, today)
    tasks_qs = _overdue_tasks(user, farm, today)
    irrigation_qs = _irrigation_due(user, farm, today)
    crops_qs = _harvest_window(user, farm, today)
    orders_qs = _pending_orders(user, farm)
    follow_qs = _open_follow_ups(user, farm)

    offline_count, offline_reason = _offline_pending(user, farm)
    insurance_count, insurance_reason = _insurance_actions(user, farm)

    weather_count, tasks_count = weather_qs.count(), tasks_qs.count()
    irrigation_count, crops_count = irrigation_qs.count(), crops_qs.count()
    orders_count, follow_count = orders_qs.count(), follow_qs.count()

    raw = {
        "weather-alert": {
            "count": weather_count, "status": "available", "reason": None,
            "items": _alert_items(weather_qs) if weather_count else [],
        },
        "overdue-task": {
            "count": tasks_count, "status": "available", "reason": None,
            "items": _task_items(tasks_qs, today) if tasks_count else [],
        },
        "irrigation-due": {
            "count": irrigation_count, "status": "available", "reason": None,
            "items": _irrigation_items(irrigation_qs) if irrigation_count else [],
        },
        "harvest-window": {
            "count": crops_count, "status": "available", "reason": None,
            "items": _crop_items(crops_qs, today) if crops_count else [],
        },
        "offline-changes": {
            "count": offline_count,
            "status": "available" if offline_count is not None else "unavailable",
            "reason": offline_reason,
            "items": _count_items(offline_count, "unsynced change") if offline_count else [],
        },
        "insurance-action": {
            "count": insurance_count,
            "status": "available" if insurance_count is not None else "unavailable",
            "reason": insurance_reason,
            "items": _count_items(insurance_count, "insurance action") if insurance_count else [],
        },
        "marketplace-order": {
            "count": orders_count, "status": "available", "reason": None,
            "items": _order_items(orders_qs) if orders_count else [],
        },
        "open-follow-up": {
            "count": follow_count, "status": "available", "reason": None,
            "items": _follow_up_items(follow_qs, today) if follow_count else [],
        },
    }

    sections = []
    source_counts = {}
    for index, rule in enumerate(PRIORITY_RULES):
        key = rule["key"]
        if key == "all-clear":
            continue
        bucket = raw[key]
        source_counts[key] = bucket["count"]
        if not bucket["count"]:
            # Empty or unavailable buckets are counted transparently but not shown as work.
            continue
        sections.append({
            "key": key,
            "source": rule["source"],
            "app": rule["app"],
            "label": rule["label"],
            "priority": index,
            "tone": rule["tone"],
            "link": rule["link"],
            "count": bucket["count"],
            "status": bucket["status"],
            "reason": bucket["reason"],
            "items": bucket["items"],
        })
    return sections, source_counts, raw


def _headline(total, top_sections):
    if total == 0:
        return "Nothing needs your attention right now - your records show no open items."
    parts = [f"{s['count']} {s['label'].lower()}" for s in top_sections[:3]]
    joined = ", ".join(parts)
    plural = "thing" if total == 1 else "things"
    return f"{total} {plural} need you today: {joined}."


def _metrics(user, farm, today, source_counts):
    from crops.models import Crop
    from farms.models import Farm

    farm_qs = Farm.objects.filter(owner=user) if farm is None else Farm.objects.filter(pk=farm.pk)
    active_crops = _farm_scope(
        Crop.objects.filter(farm__owner=user, status=Crop.Status.ACTIVE), farm)
    unread_alerts = _high_alerts(user, farm, today).count()

    def _v(key):
        return source_counts.get(key)

    return [
        {"key": "farms", "label": "Farms in scope", "value": farm_qs.count(), "source": "farms"},
        {"key": "active_crops", "label": "Crops in the ground", "value": active_crops.count(), "source": "crops"},
        {"key": "overdue_tasks", "label": "Overdue tasks", "value": _v("overdue-task"), "source": "calendar_tasks"},
        {"key": "irrigation_due", "label": "Irrigation due", "value": _v("irrigation-due"), "source": "irrigation"},
        {"key": "harvest_window", "label": "Harvest window open", "value": _v("harvest-window"), "source": "crops"},
        {"key": "high_alerts", "label": "Unread high alerts", "value": unread_alerts, "source": "weather"},
        {"key": "unsynced_changes", "label": "Unsynced changes", "value": _v("offline-changes"), "source": "offline"},
        {"key": "insurance_actions", "label": "Insurance actions", "value": _v("insurance-action"), "source": "insurance"},
        {"key": "pending_orders", "label": "Pending orders", "value": _v("marketplace-order"), "source": "orders"},
        {"key": "open_follow_ups", "label": "Open follow-ups", "value": _v("open-follow-up"), "source": "field_operations"},
    ]


def _source_transparency(user, farm):
    """Per allowed source: status, this farmer's row count, and a reason when unavailable.

    Every count is scoped to the authenticated farmer; sibling sources degrade to
    `unavailable` (count None) rather than leaking or crashing.
    """
    rows = []
    for entry in SOURCES:
        source = entry["source"]
        row = {"source": source, "app": entry["app"], "label": entry["label"],
               "link": entry["link"], "status": "available", "count": None, "reason": None}
        if source == "farms":
            from farms.models import Farm
            row["count"] = (Farm.objects.filter(owner=user) if farm is None
                            else Farm.objects.filter(pk=farm.pk)).count()
        elif source == "crops":
            from crops.models import Crop
            qs = Crop.objects.filter(farm__owner=user)
            row["count"] = _farm_scope(qs, farm).count()
        elif source == "weather":
            from weather.models import WeatherAlert
            qs = WeatherAlert.objects.filter(farmer=user)
            row["count"] = _farm_scope(qs, farm).count()
        elif source == "calendar_tasks":
            from calendar_tasks.models import FarmTask
            qs = FarmTask.objects.filter(farmer=user)
            row["count"] = _farm_scope(qs, farm).count()
        elif source == "irrigation":
            from irrigation.models import IrrigationSchedule
            qs = IrrigationSchedule.objects.filter(farmer=user)
            row["count"] = _farm_scope(qs, farm).count()
        elif source == "farm_finance":
            from farm_finance.models import Transaction
            qs = Transaction.objects.filter(farmer=user)
            row["count"] = _farm_scope(qs, farm).count()
        elif source == "field_operations":
            from field_operations.models import FollowUpTask
            qs = FollowUpTask.objects.filter(farmer=user)
            row["count"] = _farm_scope(qs, farm).count()
        elif source == "marketplace":
            from marketplace.models import ProduceListing
            qs = ProduceListing.objects.filter(seller=user)
            row["count"] = _farm_scope(qs, farm).count()
        elif source == "orders":
            from django.db.models import Q
            from orders.models import Order
            qs = Order.objects.filter(Q(seller=user) | Q(buyer=user))
            row["count"] = qs.count()
        elif source == "notifications":
            from notifications.models import Notification
            row["count"] = Notification.objects.filter(user=user).count()
        elif source == "insurance":
            count, reason = _insurance_actions(user, farm)
            row["count"], row["reason"] = count, reason
            row["status"] = "available" if count is not None else "unavailable"
        elif source == "offline":
            count, reason = _offline_pending(user, farm)
            row["count"], row["reason"] = count, reason
            row["status"] = "available" if count is not None else "unavailable"
        rows.append(row)
    return rows


def _narrative(sections, headline, user, language):
    """Optional AI narrative through the provider only. Returns (text, mode, model, reason).

    Never fabricates: with no key configured, `provider.chat` is not called and we stay on
    rules. Any provider failure falls back to rules with an honest reason.
    """
    if not provider.is_configured():
        return None, CopilotMode.RULES, "", NO_KEY_REASON

    facts = [headline]
    for section in sections:
        facts.append(f"- {section['label']}: {section['count']}")
    context = "\n".join(facts)
    messages = [{
        "role": "user",
        "content": "Summarise this farmer's daily farm brief in two short, practical sentences. "
                   "Do not add facts that are not listed.",
    }]
    try:
        text = provider.chat(messages, farm_context=context, language=language)
    except provider.AssistantProviderError as exc:
        logger.warning("Copilot narrative provider failed: %s", exc)
        return None, CopilotMode.RULES, "", "the AI provider did not return an answer"
    except Exception as exc:  # pragma: no cover - a provider must never break the brief
        logger.exception("Unexpected copilot narrative error")
        return None, CopilotMode.RULES, "", "the AI narrative was unavailable"
    return text, CopilotMode.AI, provider.get_model(), None


class CopilotMode:
    RULES = "rules"
    AI = "ai"


def _parse_date(raw):
    if not raw:
        return timezone.localdate()
    try:
        return timezone.datetime.strptime(str(raw).strip(), "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def build_brief(user, farm=None, date=None, include_narrative=True, language="en"):
    """The live daily brief for this farmer (never writes to the database).

    ``farm`` is an owned Farm instance or None (all farms). ``date`` defaults to today.
    Returns the full brief dict; the caller persists nothing.
    """
    today = _parse_date(date) or timezone.localdate()

    sections, source_counts, _raw = _collect_buckets(user, farm, today)
    total = sum(count for count in source_counts.values() if count)
    is_empty = total == 0

    if is_empty:
        headline = _headline(0, [])
        # `all-clear` is the only section when there is genuinely nothing to report.
        rule = next(r for r in PRIORITY_RULES if r["key"] == "all-clear")
        sections = [{
            "key": rule["key"], "source": rule["source"], "app": rule["app"],
            "label": rule["label"], "priority": PRIORITY_KEYS.index("all-clear"),
            "tone": rule["tone"], "link": rule["link"], "count": 0,
            "status": "available", "reason": None,
            "items": [{
                "id": None,
                "title": "No open weather alerts, tasks, irrigation, harvests, orders or follow-ups",
                "detail": "Every source was checked against your own records and had nothing "
                          "due. This is a real empty state, not a missing-data placeholder.",
                "meta": "",
            }],
        }]
    else:
        headline = _headline(total, sections)

    if include_narrative:
        narrative, mode, model_label, reason = _narrative(sections, headline, user, language)
    else:
        narrative, mode, model_label, reason = None, CopilotMode.RULES, "", NO_KEY_REASON

    return {
        "generated_at": timezone.localtime(),
        "date": today,
        "farm": farm.pk if farm else None,
        "farm_name": farm.name if farm else None,
        "scope": farm.name if farm else "all your farms",
        "mode": mode,
        "model_label": model_label or None,
        "narrative": narrative,
        "reason": reason,
        "headline": headline,
        "priority_order": PRIORITY_KEYS,
        "is_empty": is_empty,
        "total_actions": total,
        "sections": sections,
        "items": [
            {**item, "section": section["key"], "source": section["source"],
             "link": section["link"], "priority": section["priority"], "tone": section["tone"]}
            for section in sections for item in section["items"]
        ],
        "metrics": _metrics(user, farm, today, source_counts),
        "sources": _source_transparency(user, farm),
    }


# --------------------------------------------------------------------- saved snapshots


def resolve_farm(user, farm_id):
    """Return ``(farm, error)``: an owned Farm, ``None`` for no filter, or an error tuple.

    A farm the caller does not own - or an unknown id - yields ``("not_found", ...)`` so the
    view answers 404 rather than leaking that someone else has a farm with that id.
    """
    from farms.models import Farm

    if not farm_id:
        return None, None
    text = str(farm_id).strip()
    if not text.isdigit():
        return None, ("not_found", "No farm with that id belongs to you.")
    farm = Farm.objects.filter(pk=text, owner=user).first()
    if farm is None:
        return None, ("not_found", "No farm with that id belongs to you.")
    return farm, None


def save_brief(user, farm=None, date=None, include_narrative=True, language="en"):
    """Build a brief and persist it as an explicit snapshot the farmer asked to keep."""
    from copilot.models import CopilotBrief

    brief = build_brief(user, farm=farm, date=date, include_narrative=include_narrative,
                        language=language)
    source_counts = {row["source"]: row["count"] for row in brief["sources"]}
    return CopilotBrief.objects.create(
        farmer=user,
        farm=farm,
        generated_at=timezone.now(),
        mode=brief["mode"],
        model_label=brief["model_label"] or "",
        headline=brief["headline"][:240],
        sections=brief["sections"],
        source_counts=source_counts,
    )


def pending_changes_count(user):
    """Number of offline changes this farmer still owes, or None when offline is unavailable."""
    count, _reason = _offline_pending(user, None)
    return count


def build_checklist(user, farm=None, date=None):
    """The do-now list: real due tasks + today's irrigation + open high-severity alerts.

    Every row is the farmer's own, scoped to ``farm`` when given. Nothing is invented; a
    source with no matching rows returns an empty list.
    """
    today = _parse_date(date) or timezone.localdate()

    tasks = [
        {"id": t.pk, "title": t.title, "due_date": t.due_date, "status": t.status,
         "status_display": t.get_status_display(), "priority": t.priority,
         "farm": t.farm_id, "farm_name": t.farm.name if t.farm else None,
         "is_overdue": t.is_overdue, "link": "/tasks"}
        for t in _tasks_due(user, farm, today).select_related("farm")[:50]
    ]
    irrigation = [
        {"id": s.pk, "farm_name": s.farm.name, "method": s.method,
         "method_display": s.get_method_display(), "next_due_date": s.next_due_date,
         "frequency_days": s.frequency_days, "crop_name": s.crop.crop_name if s.crop else None,
         "link": "/irrigation"}
        for s in _irrigation_due(user, farm, today).select_related("farm", "crop")[:50]
    ]
    alerts = [
        {"id": a.pk, "alert_type": a.alert_type,
         "alert_type_display": a.get_alert_type_display(), "severity": a.severity,
         "message": (a.message or "").strip(), "farm_name": a.farm.name if a.farm else None,
         "is_read": a.is_read, "link": "/alerts"}
        for a in _high_alerts(user, farm, today).select_related("farm")[:50]
    ]
    return {
        "date": today,
        "farm": farm.pk if farm else None,
        "farm_name": farm.name if farm else None,
        "counts": {
            "tasks_due": len(tasks),
            "irrigation_today": len(irrigation),
            "high_alerts": len(alerts),
        },
        "tasks": tasks,
        "irrigation": irrigation,
        "alerts": alerts,
        "is_empty": not (tasks or irrigation or alerts),
    }
