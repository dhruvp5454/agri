"""Insurance policy bookkeeping, the claim status machine, evidence handling and summaries.

Every write to an insurance row goes through this module; the views never touch the ORM to
mutate. Three rules shape it:

1. **Django decides, not React.** Who may move a claim is checked here, on a locked row,
   against `CLAIM_TRANSITIONS` - never from the request body. A farmer may file and withdraw
   their own claim; putting it under review, settling, declining and closing are administrator
   moves. Acting on somebody else's row is refused, and the viewset's queryset turns a foreign
   id into a 404 before this code even runs, so existence never leaks.
2. **Nothing is invented.** `submitted_at` / `decided_at` / `closed_at` are stamped from the
   clock when the move happens; `settlement_amount` and `decision_notes` are whatever the
   administrator typed from the insurer's letter; every `ClaimEvent` records the actor, the
   status pair and the note. No payout is calculated and no claim is ever described as
   "approved".
3. **Notifications go to a real counterparty only.** An administrator's decision tells the
   claim's farmer. A farmer's own filing notifies no invented audience.

SQLite has no row locks in production, but `_lock` is the project's `select_for_update`
pattern (see `support/services.py`, `warehouse/services.py`), so the same code is safe on a
backend that does have them.
"""
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.db import connection, transaction
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.services import is_platform_admin
from insurance.models import (ClaimDocument, ClaimEvent, InsuranceClaim, InsurancePolicy,
                              RENEWAL_WINDOW_DAYS)
from notifications.services import notify

#: The two pages the notifications open. These routes are registered by the orchestrator.
POLICY_LINK = "/insurance"
CLAIM_LINK = "/insurance/claims"

#: The only legal claim graph. `withdrawn` and `closed` are terminal; a settled or declined
#: claim can only ever move to closed, and only an administrator closes it.
CLAIM_TRANSITIONS = {
    InsuranceClaim.Status.DRAFT: {InsuranceClaim.Status.SUBMITTED,
                                  InsuranceClaim.Status.WITHDRAWN},
    InsuranceClaim.Status.SUBMITTED: {InsuranceClaim.Status.UNDER_REVIEW,
                                      InsuranceClaim.Status.WITHDRAWN},
    InsuranceClaim.Status.UNDER_REVIEW: {InsuranceClaim.Status.SETTLED,
                                         InsuranceClaim.Status.DECLINED},
    InsuranceClaim.Status.SETTLED: {InsuranceClaim.Status.CLOSED},
    InsuranceClaim.Status.DECLINED: {InsuranceClaim.Status.CLOSED},
    InsuranceClaim.Status.WITHDRAWN: set(),
    InsuranceClaim.Status.CLOSED: set(),
}

#: Claims still on foot (filed, awaiting a decision). A draft is not yet filed, so it is out.
OPEN_CLAIM_STATUSES = [InsuranceClaim.Status.SUBMITTED, InsuranceClaim.Status.UNDER_REVIEW]

#: Statuses a farmer may still attach evidence to. A withdrawn or closed claim is finished.
DOCUMENTABLE_STATUSES = [
    InsuranceClaim.Status.DRAFT, InsuranceClaim.Status.SUBMITTED,
    InsuranceClaim.Status.UNDER_REVIEW, InsuranceClaim.Status.SETTLED,
    InsuranceClaim.Status.DECLINED,
]

#: The moves a claim's own farmer may make, versus the administrator-only moves.
FARMER_CLAIM_ACTIONS = ("submit", "withdraw")
ADMIN_CLAIM_ACTIONS = ("request-review", "settle", "decline", "close")


# --------------------------------------------------------------------- helpers


def _lock(model, **kwargs):
    qs = model.objects.filter(**kwargs)
    if connection.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs


def _text(value):
    return (value or "").strip()


def _claim(claim_id):
    claim = (_lock(InsuranceClaim, pk=claim_id)
             .select_related("policy", "farmer").first())
    if claim is None:
        raise ValidationError({"claim": "No claim with that id."})
    return claim


def _bad_transition(claim, to_status):
    return ValidationError({
        "status": (f"Cannot move this claim from '{claim.status}' to '{to_status}'. "
                   f"A claim goes draft -> submitted -> under_review -> settled or declined, "
                   f"then closed; a draft or submitted claim can be withdrawn.")
    })


def _log(claim, actor, *, from_status, to_status, note=""):
    """One append-only audit row per transition. Never skipped."""
    return ClaimEvent.objects.create(claim=claim, actor=actor, note=_text(note),
                                     from_status=from_status, to_status=to_status)


# ------------------------------------------------------------------- policies


def policy_problems(*, farmer, farm, start_date, end_date, policy_number):
    """Field-keyed problems a policy form must not save through, on the API or admin."""
    problems = {}
    if not _text(policy_number):
        problems["policy_number"] = "Enter the policy number exactly as the insurer wrote it."
    if not farmer:
        problems["farmer"] = "A policy belongs to an account."
    if farm is not None and farm.owner_id != farmer.pk:
        problems["farm"] = "Link one of your own farms."
    if start_date and end_date and end_date < start_date:
        problems["end_date"] = "Cover cannot end before it starts."
    return problems


@transaction.atomic
def create_policy(*, farmer, **fields):
    """File a policy the farmer holds. `farmer` is always the authenticated actor."""
    farm = fields.get("farm")
    problems = policy_problems(farmer=farmer, farm=farm, start_date=fields.get("start_date"),
                               end_date=fields.get("end_date"),
                               policy_number=fields.get("policy_number"))
    if problems:
        raise ValidationError(problems)
    if (InsurancePolicy.objects.filter(farmer=farmer,
                                       policy_number=_text(fields.get("policy_number")))
            .exists()):
        raise ValidationError({"policy_number": "You already have a policy with that number."})
    return InsurancePolicy.objects.create(farmer=farmer, **fields)


@transaction.atomic
def update_policy(policy_id, actor, **fields):
    """Correct a policy's own details. The owning farmer, or an administrator, may edit it."""
    policy = _lock(InsurancePolicy, pk=policy_id).select_related("farmer").first()
    if policy is None:
        raise ValidationError({"policy": "Insurance policy not found."})
    assert_policy_writable(policy, actor, "edit")
    for name, value in fields.items():
        setattr(policy, name, value)
    problems = policy_problems(farmer=policy.farmer, farm=policy.farm,
                               start_date=policy.start_date, end_date=policy.end_date,
                               policy_number=policy.policy_number)
    if problems:
        raise ValidationError(problems)
    clash = (InsurancePolicy.objects.filter(farmer=policy.farmer,
                                           policy_number=policy.policy_number)
             .exclude(pk=policy.pk).exists())
    if clash:
        raise ValidationError({"policy_number": "Another of your policies uses that number."})
    policy.save()
    return policy


@transaction.atomic
def delete_policy(policy_id, actor):
    """Remove a policy and, by cascade, its claims, evidence and history."""
    policy = _lock(InsurancePolicy, pk=policy_id).select_related("farmer").first()
    if policy is None:
        raise ValidationError({"policy": "Insurance policy not found."})
    assert_policy_writable(policy, actor, "delete")
    policy.delete()
    return {"policy": policy_id}


def assert_policy_writable(policy, actor, action):
    if is_platform_admin(actor) or actor.pk == policy.farmer_id:
        return policy
    raise PermissionDenied(
        f"Only {policy.farmer.username}, who holds this policy, or an AgriSathi administrator "
        f"can {action} it."
    )


# --------------------------------------------------------------------- claims


@transaction.atomic
def create_claim(*, farmer, policy, loss_type, event_date, estimated_loss, description,
                 affected_area=None, insurer_reference="", next_action="",
                 next_action_due=None):
    """Open a draft claim against one of the caller's own policies.

    The loss event must fall inside the policy's own cover dates - that is real data on the
    row, not a guess - and a closed policy cannot take a fresh claim.
    """
    if policy is None:
        raise ValidationError({"policy": "Pick one of your policies to claim against."})
    if policy.farmer_id != farmer.pk and not is_platform_admin(farmer):
        raise ValidationError({"policy": "Claim only against one of your own policies."})
    if policy.status == InsurancePolicy.Status.CLOSED:
        raise ValidationError({"policy": "This policy is closed, so no new claim can be filed "
                                        "on it."})
    if event_date is None:
        raise ValidationError({"event_date": "Say when the loss happened."})
    if event_date < policy.start_date or event_date > policy.end_date:
        raise ValidationError({
            "event_date": (f"The loss date must fall inside this policy's cover "
                           f"({policy.start_date} to {policy.end_date}).")
        })
    if not _text(description):
        raise ValidationError({"description": "Describe the loss before saving the claim."})
    try:
        estimated_loss = Decimal(str(estimated_loss))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError({"estimated_loss": "Enter the estimated loss as a number."})
    if estimated_loss < 0:
        raise ValidationError({"estimated_loss": "The estimated loss cannot be negative."})

    claim = InsuranceClaim.objects.create(
        policy=policy, farmer=farmer, loss_type=loss_type, event_date=event_date,
        estimated_loss=estimated_loss, affected_area=affected_area,
        description=_text(description), insurer_reference=_text(insurer_reference),
        next_action=_text(next_action), next_action_due=next_action_due,
        status=InsuranceClaim.Status.DRAFT,
    )
    _log(claim, farmer, from_status="", to_status=InsuranceClaim.Status.DRAFT,
         note="Draft claim opened.")
    return claim


def editable_when_draft(claim, actor):
    """A draft claim's own words may be corrected; nothing else and never after filing."""
    if claim.status != InsuranceClaim.Status.DRAFT:
        raise ValidationError({
            "status": (f"A {claim.get_status_display().lower()} claim cannot be edited. "
                       f"Only a draft claim can be changed.")
        })
    assert_claim_owner_or_admin(claim, actor, "edit")
    return claim


@transaction.atomic
def update_claim(claim_id, actor, **fields):
    claim = _claim(claim_id)
    editable_when_draft(claim, actor)
    for name, value in fields.items():
        setattr(claim, name, value)
    if not is_platform_admin(actor) and claim.policy.farmer_id != actor.pk:
        raise ValidationError({"policy": "Claim only against one of your own policies."})
    if not _text(claim.description):
        raise ValidationError({"description": "A claim must describe the loss."})
    if claim.event_date < claim.policy.start_date or claim.event_date > claim.policy.end_date:
        raise ValidationError({
            "event_date": (f"The loss date must fall inside the policy's cover "
                           f"({claim.policy.start_date} to {claim.policy.end_date}).")
        })
    claim.save()
    return claim


@transaction.atomic
def delete_claim(claim_id, actor):
    """A draft that never got filed may be removed by its owner; a filed one cannot."""
    claim = _claim(claim_id)
    assert_claim_owner_or_admin(claim, actor, "delete")
    if claim.status != InsuranceClaim.Status.DRAFT:
        raise ValidationError({
            "status": "Only a draft claim can be deleted. Withdraw it instead to keep the "
                      "record."
        })
    claim.delete()
    return {"claim": claim_id}


# ---------------------------------------------------------------- claim moves


def assert_claim_owner_or_admin(claim, actor, action):
    """Farmer-side gate: the claim's own farmer, or an administrator standing in."""
    if is_platform_admin(actor) or actor.pk == claim.farmer_id:
        return claim
    raise PermissionDenied(
        f"Only {claim.farmer.username}, who raised this claim, or an AgriSathi administrator "
        f"can {action} it."
    )


def assert_admin(actor, action):
    """Administrator-only gate for the review, settle, decline and close moves."""
    if is_platform_admin(actor):
        return actor
    raise PermissionDenied(
        f"Only an AgriSathi administrator can {action} a claim. The insurer's decision is "
        f"recorded by a partner or an administrator, never by the farmer."
    )


def _as_money(value, field):
    if value is None:
        return None
    if isinstance(value, str) and value.strip() == "":
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError({field: "Enter this as a number."})


#: A refusal has to name the move in the infinitive: the status label is a past tense
#: ("Settled"), and "an administrator can settled a claim" is not something to show a farmer.
_DECISION_VERBS = {
    InsuranceClaim.Status.DRAFT: "re-open",
    InsuranceClaim.Status.SUBMITTED: "submit",
    InsuranceClaim.Status.UNDER_REVIEW: "take over for review",
    InsuranceClaim.Status.SETTLED: "settle",
    InsuranceClaim.Status.DECLINED: "decline",
    InsuranceClaim.Status.WITHDRAWN: "withdraw",
    InsuranceClaim.Status.CLOSED: "close",
}


def _move(claim_id, actor, to_status, *, note, admin, settlement_amount=None,
          stamp_submit=False, stamp_decide=False, stamp_close=False):
    claim = _claim(claim_id)
    verb = _DECISION_VERBS.get(to_status, to_status.replace("_", " "))
    if admin:
        assert_admin(actor, verb)
    else:
        assert_claim_owner_or_admin(claim, actor, verb)

    if to_status not in CLAIM_TRANSITIONS[claim.status]:
        raise _bad_transition(claim, to_status)

    from_status = claim.status
    text_note = _text(note)
    claim.status = to_status
    changed = ["status", "updated_at"]

    if stamp_submit:
        claim.submitted_at = timezone.now()
        changed.append("submitted_at")
    if settlement_amount is not None:
        claim.settlement_amount = _as_money(settlement_amount, "settlement_amount")
        changed.append("settlement_amount")
    if to_status == InsuranceClaim.Status.SETTLED:
        if claim.settlement_amount is None or claim.settlement_amount <= 0:
            raise ValidationError({
                "settlement_amount": ("Record the settled amount (greater than zero) before "
                                      "marking a claim settled. It is typed from the insurer's "
                                      "letter; AgriSathi does not compute it.")
            })
    if to_status == InsuranceClaim.Status.DECLINED:
        if not text_note:
            raise ValidationError({
                "note": "Record why the insurer declined this claim before declining it."
            })
    if text_note and to_status in (InsuranceClaim.Status.SETTLED,
                                   InsuranceClaim.Status.DECLINED):
        claim.decision_notes = text_note
        changed.append("decision_notes")
    if stamp_decide:
        claim.decided_at = timezone.now()
        changed.append("decided_at")
    if stamp_close:
        claim.closed_at = timezone.now()
        changed.append("closed_at")

    claim.save(update_fields=list(dict.fromkeys(changed)))
    _log(claim, actor, from_status=from_status, to_status=to_status, note=text_note)

    # Tell the farmer when somebody other than them moved their claim. A farmer's own action
    # notifies no invented audience - the admin side has no single named recipient.
    if claim.farmer_id != actor.pk:
        notify(
            claim.farmer,
            title=f"Claim #{claim.pk} is now {claim.get_status_display().lower()}",
            message=(f"{actor.username} moved your claim ({claim.get_loss_type_display()} on "
                     f"{claim.event_date}) against policy {claim.policy.policy_number} to "
                     f"{claim.get_status_display().lower()}."
                     + (f" Note: {text_note}" if text_note else "")),
            category="task", link=CLAIM_LINK,
        )
    return claim


@transaction.atomic
def submit_claim(claim_id, actor):
    """draft -> submitted. The farmer filing their own claim; an admin may file on request."""
    return _move(claim_id, actor, InsuranceClaim.Status.SUBMITTED, note="", admin=False,
                 stamp_submit=True)


@transaction.atomic
def withdraw_claim(claim_id, actor, note=""):
    """draft|submitted -> withdrawn. The farmer steps back; the record is kept."""
    return _move(claim_id, actor, InsuranceClaim.Status.WITHDRAWN, note=note, admin=False)


@transaction.atomic
def request_review(claim_id, actor, note=""):
    """submitted -> under_review. An administrator logging that the insurer has begun work."""
    return _move(claim_id, actor, InsuranceClaim.Status.UNDER_REVIEW, note=note, admin=True)


@transaction.atomic
def settle_claim(claim_id, actor, settlement_amount=None, note=""):
    """under_review -> settled, and only with a settled amount greater than zero."""
    return _move(claim_id, actor, InsuranceClaim.Status.SETTLED, note=note, admin=True,
                 settlement_amount=settlement_amount, stamp_decide=True)


@transaction.atomic
def decline_claim(claim_id, actor, note=""):
    """under_review -> declined, and only with the insurer's reason recorded."""
    return _move(claim_id, actor, InsuranceClaim.Status.DECLINED, note=note, admin=True,
                 stamp_decide=True)


@transaction.atomic
def close_claim(claim_id, actor, note=""):
    """settled|declined -> closed. The administrative end of a decided claim."""
    return _move(claim_id, actor, InsuranceClaim.Status.CLOSED, note=note, admin=True,
                 stamp_close=True)


#: Evidence files stay under this many bytes; the API upload path checks it here because the
#: nested action hands the raw upload to this function rather than through the serializer.
MAX_UPLOAD_BYTES = 10 * 1024 * 1024

# ----------------------------------------------------------------- documents


@transaction.atomic
def add_document(*, claim_id, actor, file, label=""):
    """Attach evidence to a claim the actor owns (or an admin), while it is still open enough."""
    claim = _claim(claim_id)
    assert_claim_owner_or_admin(claim, actor, "add evidence to")
    if claim.status not in DOCUMENTABLE_STATUSES:
        raise ValidationError({
            "claim": (f"Evidence cannot be added to a {claim.get_status_display().lower()} "
                      f"claim.")
        })
    if file is None:
        raise ValidationError({"file": "Choose a file to upload."})
    size = getattr(file, "size", None)
    if size is not None and size > MAX_UPLOAD_BYTES:
        raise ValidationError({
            "file": f"This file is {size / 1048576:.1f} MB. Evidence stays under 10 MB."
        })
    document = ClaimDocument.objects.create(claim=claim, file=file, label=_text(label),
                                            uploaded_by=actor)
    _log(claim, actor, from_status=claim.status, to_status=claim.status,
         note=f"Evidence added: {document.label or document.file.name}")
    return document


@transaction.atomic
def delete_document(document_id, actor):
    """Only the account that uploaded the file, or an administrator, may remove it."""
    document = (_lock(ClaimDocument, pk=document_id)
                .select_related("claim", "uploaded_by").first())
    if document is None:
        raise ValidationError({"document": "No such claim document."})
    if not (is_platform_admin(actor) or (document.uploaded_by_id == actor.pk)):
        raise PermissionDenied(
            "Only the person who uploaded this document, or an AgriSathi administrator, can "
            "remove it."
        )
    claim = document.claim
    name = document.label or (document.file.name.rsplit("/", 1)[-1] if document.file else "")
    document.delete()
    _log(claim, actor, from_status=claim.status, to_status=claim.status,
         note=f"Evidence removed: {name}")
    return {"document": document_id, "claim": claim.pk}


# -------------------------------------------------------------------- summary


def _policy_scope(user):
    return InsurancePolicy.objects.all() if is_platform_admin(user) else InsurancePolicy.objects.filter(farmer=user)


def _claim_scope(user):
    return InsuranceClaim.objects.all() if is_platform_admin(user) else InsuranceClaim.objects.filter(farmer=user)


def build_summary(user):
    """Aggregate the caller's own insurance rows. Counts are honest zeros; the two computed
    figures are `null` (with a reason) when there is nothing to average or sum over."""
    today = timezone.localdate()
    window_end = today + timedelta(days=RENEWAL_WINDOW_DAYS)

    policies = _policy_scope(user)
    claims = _claim_scope(user)

    policies_on_file = policies.count()
    renewal_due_ids = [pk for pk, end, status in
                       policies.values_list("pk", "end_date", "status")
                       if status != InsurancePolicy.Status.CLOSED and end <= window_end]

    active_claims = claims.filter(status__in=OPEN_CLAIM_STATUSES)
    settled_value = claims.filter(
        status__in=[InsuranceClaim.Status.SETTLED, InsuranceClaim.Status.CLOSED],
        settlement_amount__isnull=False,
    ).aggregate(total=Sum("settlement_amount"))["total"]
    decided = claims.filter(submitted_at__isnull=False, decided_at__isnull=False)

    # Average days from filed to decided, computed over rows that have both stamps. SQLite
    # cannot subtract datetimes in an aggregate portably, so the small row set is averaged in
    # Python from the real values - never a fabricated figure.
    pairs = list(decided.values_list("submitted_at", "decided_at"))
    day_values = [max((d - s).total_seconds() / 86400, 0) for s, d in pairs]
    avg_days = round(sum(day_values) / len(day_values), 1) if day_values else None

    payload = {
        "scope": "all records" if is_platform_admin(user) else "your records",
        "generated_at": timezone.now(),
        "renewal_window_days": RENEWAL_WINDOW_DAYS,
        "policies_on_file": policies_on_file,
        "policies_active": policies.filter(
            status__in=[InsurancePolicy.Status.ACTIVE, InsurancePolicy.Status.RENEWAL_DUE]
        ).count(),
        "policies_renewal_due": len(renewal_due_ids),
        "open_claims": active_claims.count(),
        "draft_claims": claims.filter(status=InsuranceClaim.Status.DRAFT).count(),
        "settled_claims": claims.filter(status=InsuranceClaim.Status.SETTLED).count(),
        "declined_claims": claims.filter(status=InsuranceClaim.Status.DECLINED).count(),
        "settled_value": float(settled_value) if settled_value is not None else None,
        "settled_value_reason": (None if settled_value is not None
                                 else "No claim has a settled amount recorded yet."),
        "avg_days_to_decision": avg_days,
        "avg_days_to_decision_reason": (None if avg_days is not None
                                        else "No claim has both a submitted and a decided "
                                             "date yet."),
    }
    return payload


# Kept so callers can build a focus list without re-importing the model internals.
def claim_counts_by_status(user):
    scope = _claim_scope(user)
    rows = scope.values("status").annotate(n=Count("id"))
    return {row["status"]: row["n"] for row in rows}


# --------------------------------------------------------------- permission reads
# The serializers answer every `can_*` from these, so a button a page shows is gated by the
# same predicate + status graph the endpoint enforces on the locked row, never a second copy.

def _owner_or_admin(claim, user):
    return bool(user and user.is_authenticated
                and (is_platform_admin(user) or user.pk == claim.farmer_id))


def can_move(claim, user, to_status):
    """May this account perform the move to `to_status` on this claim, right now?"""
    if not (user and user.is_authenticated):
        return False
    if to_status not in CLAIM_TRANSITIONS.get(claim.status, set()):
        return False
    if to_status in (InsuranceClaim.Status.SUBMITTED, InsuranceClaim.Status.WITHDRAWN):
        return _owner_or_admin(claim, user)
    return is_platform_admin(user)  # under_review / settled / declined / closed


def can_edit_claim(claim, user):
    return claim.status == InsuranceClaim.Status.DRAFT and _owner_or_admin(claim, user)


def can_delete_claim(claim, user):
    return can_edit_claim(claim, user)


def can_manage_policy(policy, user):
    return bool(user and user.is_authenticated
                and (is_platform_admin(user) or user.pk == policy.farmer_id))


def can_delete_document(document, user):
    return bool(user and user.is_authenticated
                and (is_platform_admin(user) or document.uploaded_by_id == user.pk))


def can_add_document(claim, user):
    return (_owner_or_admin(claim, user)
            and claim.status in DOCUMENTABLE_STATUSES)

