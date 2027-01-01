"""Membership decisions and bulk trade, with the society's manager as the decider.

Two rules shape everything here.

1. Django enforces access, not the client. Every write on a society's rows re-reads the
   society and checks `cooperative.manager_id == actor.pk` (or an AgriSathi administrator),
   so a token for the wrong account is a 403 even if React hides the button. Reads are
   scoped by queryset in `cooperatives/views.py`, never by trimming serializer fields.
2. Nothing is invented. `joined_on` is stamped from the clock at approval, a status only
   moves along a declared transition table, and every notification names a row and an
   account that actually exist - a society with no approved members notifies nobody.

SQLite has no row locks in production but the `_lock` helper below is the project's
`select_for_update` pattern (see `equipment/services.py`), so the same code is safe on a
backend that does.
"""
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.services import is_platform_admin
from cooperatives.models import (BulkPurchaseRequest, BulkSaleListing, Cooperative,
                                 CooperativeMember)
from notifications.services import notify

#: In-app link the cooperative workspace opens; the same page lists requests and asks.
COOPERATIVE_LINK = "/cooperative/members"

#: Statuses that mean "this farmer is already in the queue or in the society", so a
#: second request from the same account adds nothing to decide.
BLOCKING = [CooperativeMember.Status.PENDING, CooperativeMember.Status.APPROVED]
#: Membership requests the manager still has to decide.
DECIDABLE = [CooperativeMember.Status.PENDING]
#: Sale statuses an outside buyer may see, and the ones the dashboard counts as on offer.
LISTED = [BulkSaleListing.Status.OPEN, BulkSaleListing.Status.RESERVED]
#: Purchase asks still taking supplier quotes; `quoted` asks are counted separately.
SEEKING = [BulkPurchaseRequest.Status.OPEN]
#: A membership that grants the farmer the right to leave afterwards.
LEFTABLE = [CooperativeMember.Status.PENDING, CooperativeMember.Status.APPROVED]

MEMBERSHIP_DECISIONS = {
    CooperativeMember.Status.PENDING: {CooperativeMember.Status.APPROVED,
                                       CooperativeMember.Status.REJECTED},
    CooperativeMember.Status.APPROVED: set(),
    CooperativeMember.Status.REJECTED: set(),
    CooperativeMember.Status.LEFT: set(),
}

PURCHASE_TRANSITIONS = {
    BulkPurchaseRequest.Status.OPEN: {BulkPurchaseRequest.Status.QUOTED,
                                      BulkPurchaseRequest.Status.CLOSED,
                                      BulkPurchaseRequest.Status.CANCELLED},
    BulkPurchaseRequest.Status.QUOTED: {BulkPurchaseRequest.Status.CLOSED,
                                       BulkPurchaseRequest.Status.CANCELLED},
    BulkPurchaseRequest.Status.CLOSED: set(),
    BulkPurchaseRequest.Status.CANCELLED: set(),
}

SALE_TRANSITIONS = {
    BulkSaleListing.Status.OPEN: {BulkSaleListing.Status.RESERVED,
                                  BulkSaleListing.Status.CLOSED},
    BulkSaleListing.Status.RESERVED: {BulkSaleListing.Status.SOLD,
                                      BulkSaleListing.Status.OPEN},
    BulkSaleListing.Status.SOLD: set(),
    BulkSaleListing.Status.CLOSED: set(),
}

#: Statuses a manager may put an offer into through `mark_bulk_sale`. `sold` is only
#: reachable from `reserved`, so the transition table - not this list - is the guard.
SALE_TARGETS = [BulkSaleListing.Status.RESERVED, BulkSaleListing.Status.SOLD,
                BulkSaleListing.Status.OPEN, BulkSaleListing.Status.CLOSED]
PURCHASE_TARGETS = [BulkPurchaseRequest.Status.QUOTED, BulkPurchaseRequest.Status.CANCELLED,
                    BulkPurchaseRequest.Status.CLOSED]

#: Only these columns may be written when a row is created, so a stray key cannot be
#: silently swallowed by `**fields`.
PURCHASE_FIELDS = ("title", "input_type", "quantity", "unit", "needed_by", "budget", "notes")
SALE_FIELDS = ("crop_name", "quantity_tonnes", "price_per_quintal", "available_from",
               "location")


def _lock(model, **kwargs):
    qs = model.objects.filter(**kwargs)
    if connection.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs


def get_society(cooperative_id, *, field="cooperative"):
    society = Cooperative.objects.filter(pk=cooperative_id).first()
    if society is None:
        raise ValidationError({field: "No cooperative society with that id."})
    return society


def assert_manager(society, user, action):
    """The object-level check: only this society's manager, or an AgriSathi admin."""
    if society.manager_id != getattr(user, "pk", None) and not is_platform_admin(user):
        raise PermissionDenied(
            f"Only the manager of {society.name}, or an AgriSathi administrator, "
            f"can {action}."
        )
    return society


def _merge_note(current, extra):
    """Keep the farmer's own words and append the manager's, inside the 200 char column."""
    extra = (extra or "").strip()
    if not extra:
        return current
    combined = f"{current} | {extra}".strip() if current else extra
    return combined[:200]


def _notify_members(society, *, actor, title, message, category="order"):
    """Tell this society's approved members about its own bulk trade.

    Real recipients only: an approved membership row per notification, none at all when
    the society has no approved members yet.
    """
    memberships = (CooperativeMember.objects
                   .filter(cooperative=society, status=CooperativeMember.Status.APPROVED)
                   .select_related("farmer"))
    for membership in memberships:
        if membership.farmer_id == getattr(actor, "pk", None):
            continue
        notify(membership.farmer, title=title, message=message, category=category,
               link=COOPERATIVE_LINK)


def _unknown_fields(fields, allowed):
    unknown = sorted(set(fields) - set(allowed))
    if unknown:
        raise ValidationError({
            "fields": f"Not settable here: {', '.join(unknown)}. "
                      f"Allowed: {', '.join(allowed)}."
        })


# ---------------------------------------------------------------- memberships

@transaction.atomic
def request_membership(*, cooperative_id, farmer, note=""):
    """A farmer asks to join; the society's manager has to say yes or no.

    The model allows one row per farmer per society, so asking again after a rejection or
    after leaving reopens that same row as `pending` rather than adding a second entry the
    manager would decide twice. A request that is already pending, or already approved, is
    refused with the current status named.
    """
    society = get_society(cooperative_id)
    if society.manager_id == farmer.pk:
        raise ValidationError({
            "cooperative": f"You already run {society.name}, so you are not a member "
                           f"who can ask to join it."
        })
    clean_note = (note or "").strip()[:200]
    existing = CooperativeMember.objects.filter(cooperative=society, farmer=farmer).first()
    if existing is not None and existing.status in BLOCKING:
        raise ValidationError({
            "cooperative": (
                f"Your membership of {society.name} is already '{existing.status}', "
                f"so there is nothing to request again."
            )
        })
    if existing is not None:
        existing.status = CooperativeMember.Status.PENDING
        existing.joined_on = None
        existing.note = clean_note
        existing.save(update_fields=["status", "joined_on", "note", "updated_at"])
        membership = existing
    else:
        membership = CooperativeMember.objects.create(
            cooperative=society, farmer=farmer, status=CooperativeMember.Status.PENDING,
            note=clean_note,
        )
    notify(society.manager,
           title=f"Join request for {society.name}",
           message=f"{farmer.username} asked to join {society.name}. "
                   f"Approve or reject them from the cooperative page.",
           category="task", link=COOPERATIVE_LINK)
    return membership


@transaction.atomic
def decide_membership(*, membership_id, manager, approve, note=""):
    """Approve (stamps `joined_on` today) or reject - pending rows only."""
    membership = (_lock(CooperativeMember, pk=membership_id)
                  .select_related("cooperative", "farmer").first())
    if membership is None:
        raise ValidationError({"membership": "No such membership request."})
    assert_manager(membership.cooperative, manager,
                   "approve or reject a membership request for this society")
    target = (CooperativeMember.Status.APPROVED if approve
              else CooperativeMember.Status.REJECTED)
    if target not in MEMBERSHIP_DECISIONS[membership.status]:
        raise ValidationError({
            "status": (
                f"This request is already '{membership.status}', so it cannot be "
                f"{'approved' if approve else 'rejected'}."
            )
        })
    membership.status = target
    membership.joined_on = timezone.localdate() if approve else None
    membership.note = _merge_note(membership.note, note)
    membership.save(update_fields=["status", "joined_on", "note", "updated_at"])
    notify(membership.farmer,
           title=f"Membership {target}",
           message=(f"{manager.username} {target} your request to join "
                    f"{membership.cooperative.name}."
                    + (f" Note: {note.strip()}" if note and note.strip() else "")
                    + (f" You have been a member since {membership.joined_on}." if approve
                       else "")),
           category="task", link=COOPERATIVE_LINK)
    return membership


@transaction.atomic
def leave_membership(*, membership_id, actor):
    """A member withdraws a pending request or leaves the society; the manager may also
    record that a member left. Terminal - re-joining is a fresh request."""
    membership = (_lock(CooperativeMember, pk=membership_id)
                  .select_related("cooperative", "farmer").first())
    if membership is None:
        raise ValidationError({"membership": "No such membership."})
    is_farmer = membership.farmer_id == actor.pk
    if not is_farmer:
        assert_manager(membership.cooperative, actor,
                       "record that a member left this society")
    if membership.status not in LEFTABLE:
        raise ValidationError({
            "status": (
                f"This membership is '{membership.status}', so there is nothing to leave."
                if is_farmer else
                f"Only an approved member can be recorded as having left; this one is "
                f"'{membership.status}' - reject the request instead."
            )
        })
    membership.status = CooperativeMember.Status.LEFT
    membership.save(update_fields=["status", "updated_at"])
    if is_farmer:
        notify(membership.cooperative.manager,
               title=f"{membership.farmer.username} left {membership.cooperative.name}",
               message=(f"{actor.username} withdrew their request to join "
                        f"{membership.cooperative.name}."
                        if membership.joined_on is None else
                        f"{actor.username} stopped being a member of "
                        f"{membership.cooperative.name} on {timezone.localdate()}."),
               category="task", link=COOPERATIVE_LINK)
    else:
        notify(membership.farmer,
               title=f"Membership ended at {membership.cooperative.name}",
               message=f"{actor.username} recorded that you are no longer a member of "
                       f"{membership.cooperative.name}.",
               category="task", link=COOPERATIVE_LINK)
    return membership

# ---------------------------------------------------------------- bulk purchases


@transaction.atomic
def create_bulk_purchase(*, cooperative_id, user, **fields):
    """The society's manager raises an input ask for its members."""
    society = get_society(cooperative_id)
    assert_manager(society, user, "raise a bulk purchase ask for this society")
    _unknown_fields(fields, PURCHASE_FIELDS)
    purchase = BulkPurchaseRequest.objects.create(
        cooperative=society, created_by=user,
        status=BulkPurchaseRequest.Status.OPEN, **fields
    )
    _notify_members(
        society, actor=user,
        title=f"Bulk purchase ask: {purchase.title}",
        message=(f"{user.username} opened an ask for {purchase.quantity} {purchase.unit} of "
                 f"{purchase.get_input_type_display()} for {society.name}"
                 + (f", needed by {purchase.needed_by}" if purchase.needed_by else "")
                 + ". Tell the society office if your farm needs part of it."),
    )
    return purchase


def _move_purchase(purchase_id, user, target):
    with transaction.atomic():
        purchase = (_lock(BulkPurchaseRequest, pk=purchase_id)
                    .select_related("cooperative", "created_by").first())
        if purchase is None:
            raise ValidationError({"purchase": "No such bulk purchase request."})
        assert_manager(purchase.cooperative, user,
                       "change the status of a bulk purchase ask for this society")
        if target not in PURCHASE_TRANSITIONS[purchase.status]:
            raise ValidationError({
                "status": (f"Cannot move a bulk purchase ask from '{purchase.status}' "
                           f"to '{target}'.")
            })
        purchase.status = target
        purchase.save(update_fields=["status", "updated_at"])
        _notify_members(
            purchase.cooperative, actor=user,
            title=f"Bulk purchase ask {target}: {purchase.title}",
            message=(f"{user.username} marked the ask for {purchase.quantity} "
                     f"{purchase.unit} of {purchase.get_input_type_display()} at "
                     f"{purchase.cooperative.name} as {target}."),
        )
        return purchase


@transaction.atomic
def close_bulk_purchase(*, purchase_id, user):
    """open/quoted -> closed. A cancelled or already closed ask is a 400, not a no-op."""
    return _move_purchase(purchase_id, user, BulkPurchaseRequest.Status.CLOSED)


@transaction.atomic
def mark_bulk_purchase(*, purchase_id, user, status):
    """Record that quotes arrived, or that the ask is off. `closed` goes through the
    same transition table as `close_bulk_purchase`."""
    if status not in PURCHASE_TARGETS:
        raise ValidationError({
            "status": f"Choose one of: {', '.join(PURCHASE_TARGETS)}."
        })
    return _move_purchase(purchase_id, user, status)


# ---------------------------------------------------------------- bulk sales


@transaction.atomic
def create_bulk_sale(*, cooperative_id, user, **fields):
    """The society's manager puts bulk produce on offer."""
    society = get_society(cooperative_id)
    assert_manager(society, user, "publish a bulk sale offer for this society")
    _unknown_fields(fields, SALE_FIELDS)
    sale = BulkSaleListing.objects.create(
        cooperative=society, created_by=user,
        status=BulkSaleListing.Status.OPEN, **fields
    )
    _notify_members(
        society, actor=user,
        title=f"Bulk sale offer: {sale.quantity_tonnes} t {sale.crop_name}",
        message=(f"{user.username} listed {sale.quantity_tonnes} tonnes of {sale.crop_name} "
                 f"from {society.name} at Rs {sale.price_per_quintal} per quintal"
                 + (f", available from {sale.available_from}" if sale.available_from else "")
                 + ". Approach the society office to buy."),
    )
    return sale


@transaction.atomic
def mark_bulk_sale(*, sale_id, user, status):
    """open -> reserved -> sold, open -> closed, reserved -> open to release it.

    Only `status` changes; AgriSathi does not take a booking amount, so there is no
    buyer, price or invoice written here.
    """
    if status not in SALE_TARGETS:
        raise ValidationError({"status": f"Choose one of: {', '.join(SALE_TARGETS)}."})
    with transaction.atomic():
        sale = (_lock(BulkSaleListing, pk=sale_id)
                .select_related("cooperative", "created_by").first())
        if sale is None:
            raise ValidationError({"sale": "No such bulk sale listing."})
        assert_manager(sale.cooperative, user,
                       "change the status of a bulk sale offer for this society")
        if status not in SALE_TRANSITIONS[sale.status]:
            raise ValidationError({
                "status": (f"Cannot move a bulk sale offer from '{sale.status}' "
                           f"to '{status}'.")
            })
        sale.status = status
        sale.save(update_fields=["status", "updated_at"])
        _notify_members(
            sale.cooperative, actor=user,
            title=f"Bulk sale {status}: {sale.crop_name}",
            message=(f"{user.username} marked the {sale.quantity_tonnes} t offer of "
                     f"{sale.crop_name} at {sale.cooperative.name} as {status}."),
        )
        return sale
