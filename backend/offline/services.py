"""Offline sync ledger - registration, result recording, change feed and summary.

Two rules shape this module, both inherited from the house pattern in
`support/services.py`:

1. **Django decides.** A batch belongs to exactly one user; `client_batch_id` is unique per
   user and `client_mutation_id` is unique per user, so a replay cannot double-apply and one
   farmer can never record a result onto another's mutation. Cross-tenant lookups raise
   `LookupFailed`, which the views turn into a 404 (never 403) so row existence is not leaked.
2. **Nothing is invented.** Batch status, applied/failed counts and the summary are all
   *derived* from the mutation rows that were genuinely recorded. The change feed reads real
   rows through `TimeStampedModel.updated_at` and reports a deletion by comparing id sets -
   it never writes anything and never echoes a stored payload.

SQLite has no row locks in production, but `_lock` is the project-wide `select_for_update`
pattern, so the same code is safe on a backend that does.
"""
import datetime

from django.db import connection, transaction
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from rest_framework.exceptions import ValidationError

from offline.models import SyncBatch, SyncMutation

#: The link a completion notice opens - one of the frontend routes the orchestrator ships.
OFFLINE_LINK = "/offline"

#: The change feed never returns more than this many rows, whatever the query asks for.
CHANGE_FEED_LIMIT = 200

#: The four real tables a farmer's offline edits replay into, addressed by these tokens.
#: Imported lazily inside the feed so loading this app never depends on a sibling building.
FEED_RESOURCES = ("tasks", "crops", "farms", "finance")

#: HTTP verbs a queued mutation may carry. Anything else is a bad request, not a stored row.
ALLOWED_METHODS = ("POST", "PUT", "PATCH", "DELETE")


class LookupFailed(Exception):
    """A row the caller named does not exist *for them* - the view answers 404."""


# ---------------------------------------------------------------- helpers


def _lock(model, **kwargs):
    qs = model.objects.filter(**kwargs)
    if connection.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs


def _text(value):
    return str(value).strip() if value is not None else ""


def _clean_method(value):
    method = _text(value).upper()
    if method not in ALLOWED_METHODS:
        raise ValidationError({"method": f"Queued calls must be one of "
                                         f"{', '.join(ALLOWED_METHODS)}; got '{value}'."})
    return method


def _is_applied(result_status):
    return result_status is not None and 200 <= int(result_status) < 300


def _is_failed(result_status):
    return result_status is not None and int(result_status) >= 400


# ---------------------------------------------------------------- batch status


def recompute_batch(batch):
    """Derive applied/failed counts and status from the mutation rows that exist.

    Status is never taken from the wire: `registered` while nothing has been resolved,
    `completed` once every queued call in the batch is applied, `partial` the moment a
    resolved mutation is still unapplied (a failure, or a gap between attempts).
    """
    mutations = list(batch.mutations.all())
    total = len(mutations)
    applied = sum(1 for m in mutations if _is_applied(m.result_status))
    failed = sum(1 for m in mutations if _is_failed(m.result_status))
    resolved = sum(1 for m in mutations if m.result_status is not None)

    batch.mutation_count = total
    batch.applied_count = applied
    batch.failed_count = failed

    if total == 0 or (applied == total and resolved == total):
        batch.status = SyncBatch.Status.COMPLETED
    elif resolved == 0:
        batch.status = SyncBatch.Status.REGISTERED
    else:
        batch.status = SyncBatch.Status.PARTIAL
    batch.save(update_fields=["mutation_count", "applied_count", "failed_count",
                              "status", "updated_at"])
    return batch


# ---------------------------------------------------------------- registration


@transaction.atomic
def register_batch(*, user, client_batch_id, device_label="", mutations=None):
    """Idempotently record one device queue and tell the client what it still owes.

    Returns ``(batch, already_applied, pending)`` where the id lists are
    `client_mutation_id` strings. Re-registering the same `client_batch_id` re-touches
    nothing - it returns the existing batch and the outcomes already on file, which is
    exactly what stops a flaky resend from double-applying.
    """
    clean_id = _text(client_batch_id)
    if not clean_id:
        raise ValidationError({"client_batch_id": "Every batch needs a browser-minted id."})

    existing = _lock(SyncBatch, user=user, client_batch_id=clean_id).first()
    if existing is not None:
        rows = list(existing.mutations.all())
        applied = [m.client_mutation_id for m in rows if _is_applied(m.result_status)]
        pending = [m.client_mutation_id for m in rows if m.result_status is None]
        return existing, applied, pending

    batch = SyncBatch.objects.create(
        user=user, client_batch_id=clean_id, device_label=_text(device_label)[:120],
        requested_at=timezone.now(), status=SyncBatch.Status.REGISTERED,
    )

    # A mutation id is unique per user across *all* their batches, so a client that reused
    # an id on a fresh batch must not collide - those are skipped and reported as already
    # owed elsewhere rather than crashing the whole registration.
    seen = set()
    used_before = set(SyncMutation.objects.filter(user=user).values_list(
        "client_mutation_id", flat=True))
    created = []
    for raw in mutations or []:
        mid = _text((raw or {}).get("client_mutation_id"))
        if not mid or mid in seen:
            continue
        seen.add(mid)
        if mid in used_before:
            continue
        created.append(SyncMutation(
            user=user, batch=batch, client_mutation_id=mid[:64],
            method=_clean_method(raw.get("method")),
            path=_text(raw.get("path"))[:300],
            resource=_text(raw.get("resource"))[:40],
            payload=(raw.get("payload") if isinstance(raw.get("payload"), dict) else {}),
        ))
    if created:
        SyncMutation.objects.bulk_create(created)

    recompute_batch(batch)
    batch.refresh_from_db()
    pending = [m.client_mutation_id for m in batch.mutations.filter(result_status__isnull=True)]
    return batch, [], pending


# ---------------------------------------------------------------- result recording


@transaction.atomic
def record_result(*, user, batch_id, client_mutation_id, result_status,
                  result_ref="", error=""):
    """Store the outcome of one replay and re-derive the batch.

    The batch must belong to `user` and the mutation must live inside that batch, or we
    raise `LookupFailed` - the view answers 404 so a stranger cannot probe which
    `client_mutation_id`s exist.
    """
    batch = _lock(SyncBatch, pk=batch_id, user=user).first()
    if batch is None:
        raise LookupFailed("No such batch for your account.")

    mid = _text(client_mutation_id)
    mutation = _lock(SyncMutation, batch=batch, client_mutation_id=mid).first()
    if mutation is None:
        raise LookupFailed("That mutation is not part of this batch.")

    try:
        status_int = int(result_status)
    except (TypeError, ValueError):
        raise ValidationError({"result_status": "Record a numeric HTTP status code."})
    if not (100 <= status_int <= 599):
        raise ValidationError({"result_status": "HTTP status must be between 100 and 599."})

    mutation.result_status = status_int
    mutation.result_ref = _text(result_ref)[:120]
    mutation.error = _text(error)[:255]
    mutation.applied_at = timezone.now() if _is_applied(status_int) else None
    mutation.save(update_fields=["result_status", "result_ref", "error", "applied_at",
                                 "updated_at"])

    recompute_batch(batch)
    return mutation


@transaction.atomic
def complete_batch(*, user, batch_id):
    """Finalise a batch from the results already recorded and stamp the clock.

    The status is recomputed (never asserted), and `completed_at` is set only when the
    derived status is terminal (`completed` or `partial`). A batch with nothing resolved
    stays `registered` and gains no completion time - we do not invent a successful sync.
    """
    batch = _lock(SyncBatch, pk=batch_id, user=user).first()
    if batch is None:
        raise LookupFailed("No such batch for your account.")

    recompute_batch(batch)
    if batch.status in (SyncBatch.Status.COMPLETED, SyncBatch.Status.PARTIAL):
        batch.completed_at = timezone.now()
        batch.save(update_fields=["completed_at", "updated_at"])
        _notify_completion(batch)
    return batch


def _notify_completion(batch):
    """Tell the owner their queue landed. Counts only - never payload, never contents."""
    from notifications.services import notify

    notify(
        batch.user,
        title="Offline changes synced",
        message=(f"{batch.applied_count} of {batch.mutation_count} queued change(s) applied"
                 + (f", {batch.failed_count} failed" if batch.failed_count else "")
                 + "."),
        category="system",
        link=OFFLINE_LINK,
    )


# ---------------------------------------------------------------- pending list


def pending_mutations(*, user, resource=None):
    """Queue items the client still owes: no result recorded yet, newest batch first."""
    qs = SyncMutation.objects.filter(user=user, result_status__isnull=True).select_related(
        "batch")
    token = _text(resource)
    if token:
        qs = qs.filter(resource=token)
    return qs.order_by("-batch__requested_at", "created_at", "id")


# ---------------------------------------------------------------- change feed


def _feed_queries(user):
    """The four real tables a farmer may edit offline, scoped to only their own rows.

    Imported lazily so a sibling app that has not been built yet cannot break this one,
    and so this module stays importable on a bare tree.
    """
    from calendar_tasks.models import FarmTask
    from crops.models import Crop
    from farm_finance.models import Transaction
    from farms.models import Farm

    def label_task(row):
        return row.title or "Untitled task"

    def label_crop(row):
        name = row.crop_name or "Crop"
        return f"{name} ({row.variety})" if row.variety else name

    def label_farm(row):
        return row.name or "Untitled farm"

    def label_finance(row):
        if row.description:
            return row.description
        return f"{row.get_type_display()} {row.amount}"

    return {
        "tasks": (FarmTask.objects.filter(farmer=user), label_task),
        "crops": (Crop.objects.filter(farm__owner=user), label_crop),
        "farms": (Farm.objects.filter(owner=user), label_farm),
        "finance": (Transaction.objects.filter(farmer=user), label_finance),
    }


def parse_since(raw):
    """Parse the `?since=` ISO timestamp; reject garbage rather than guess a floor.

    Accepts a full ISO datetime or a bare date (read as midnight UTC). Anything else
    raises `ValidationError` so the view answers 400, and a caller cannot silently widen
    the feed with an unparseable value. A space is tolerated as the ISO separator because
    the browser sends the timestamp inside a query string, where `+` decodes to a space.
    """
    text = _text(raw)
    if not text:
        raise ValidationError({"since": "Provide an ISO timestamp to read changes since."})
    parsed = None
    # The timestamp arrives through a query string, where a `+` offset (UTC is `+00:00`) is
    # decoded to a space, so also try re-joining the offset and swapping the date separator.
    for candidate in (text, text.replace(" ", "+"), text.replace(" ", "T", 1)):
        try:
            parsed = parse_datetime(candidate)
            if parsed is None:
                date_only = parse_date(candidate)
                if date_only is not None:
                    parsed = timezone.datetime.combine(date_only, timezone.datetime.min.time())
                    parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
        except (ValueError, TypeError):
            parsed = None
        if parsed is not None:
            break
    if parsed is None:
        raise ValidationError({"since": f"'{text}' is not a valid ISO date or datetime."})
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def change_feed(*, user, since, resources=None, known=None):
    """A read-only view of the farmer's own rows changed since `since`, capped at 200.

    * Every row comes from a queryset already filtered to `user`'s ownership; another
      farmer's ids simply are not there, so nothing can leak and nothing is written.
    * `deleted` is detected by comparing id sets: an id the client says it saw (`known`)
      that no longer resolves to one of the user's rows is reported as deleted.
    * Each item is labelled with a field a human would recognise, never a stored payload.
    """
    queries = _feed_queries(user)
    wanted = [r for r in (resources or list(FEED_RESOURCES)) if r in queries]
    if not wanted:
        wanted = list(FEED_RESOURCES)

    items = []
    current_ids = {}
    for token in wanted:
        qs, label = queries[token]
        rows = qs.filter(updated_at__gte=since).order_by("-updated_at")[:CHANGE_FEED_LIMIT]
        for row in rows:
            items.append({
                "resource": token, "id": row.pk, "label": label(row),
                "updated_at": row.updated_at, "deleted": False,
            })
        current_ids[token] = set(qs.values_list("pk", flat=True))

    # Deletion detection: only compare against resources the client actually named as known.
    for token, ids in (known or {}).items():
        if token not in queries or token not in current_ids:
            continue
        for row_id in ids:
            if row_id not in current_ids[token]:
                items.append({
                    "resource": token, "id": row_id, "label": None,
                    "updated_at": None, "deleted": True,
                })

    items.sort(key=lambda item: (item["updated_at"] is None,
                                 -(item["updated_at"].timestamp()
                                   if item["updated_at"] else 0)))
    return items[:CHANGE_FEED_LIMIT]


# ---------------------------------------------------------------- summary


def summary(*, user):
    """Aggregate the ledger for this user. Honest nulls when there is nothing to compute."""
    batches = SyncBatch.objects.filter(user=user)
    batch_total = batches.count()
    pending = SyncMutation.objects.filter(user=user, result_status__isnull=True).count()
    applied = SyncMutation.objects.filter(
        user=user, result_status__gte=200, result_status__lt=300).count()
    failed = SyncMutation.objects.filter(user=user, result_status__gte=400).count()

    last_completed = batches.filter(
        status=SyncBatch.Status.COMPLETED).order_by("-completed_at", "-requested_at").first()
    last_sync = last_completed.completed_at if last_completed else None

    reason = None
    if last_sync is None:
        if batch_total == 0:
            reason = "No offline batch has been registered from this account yet."
        else:
            reason = "Registered batches have not all landed yet; there is no completed sync."

    return {
        "batches": batch_total,
        "pending": pending,
        "applied": applied,
        "failures": failed,
        "last_sync": last_sync,
        "reason": reason,
    }
