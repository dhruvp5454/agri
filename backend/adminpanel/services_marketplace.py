"""Marketplace, order and booking oversight - the actions a seller or buyer cannot take.

Removal and cancellation always carry a reason, notify the person affected, and append to
the trail the platform already keeps (`OrderStatusEvent`, `AuditEvent`) rather than starting
a second log. A buyer's message text is never returned to an administrator: order rows are
identifiable without reading what a farmer typed.
"""
from __future__ import annotations

from django.db.models import Count, Q, Sum

from adminpanel.services_accounts import AdminActionError
from equipment.models import Booking
from marketplace.models import ProduceListing
from orders.models import Order, OrderStatusEvent

#: Statuses an administrator may still act on. A completed or cancelled order is history.
OPEN_ORDER_STATUSES = [Order.Status.PENDING, Order.Status.ACCEPTED]
OPEN_BOOKING_STATUSES = [Booking.Status.REQUESTED, Booking.Status.APPROVED]


def _notify(user, title: str, body: str, *, category="system", link=""):
    from notifications.models import Notification

    return Notification.objects.create(
        user=user, title=title[:200], message=body, category=category, link=link
    )


def listings(*, search="", status="", state="", seller=""):
    qs = ProduceListing.objects.select_related("seller", "farm").annotate(
        order_count=Count("orders"),
        order_value=Sum("orders__total"),
    )
    if search:
        qs = qs.filter(Q(crop_name__icontains=search) | Q(seller__username__icontains=search)
                       | Q(location__icontains=search))
    if status:
        if status not in ProduceListing.Status.values:
            raise AdminActionError(f"'{status}' is not a listing state.", code="unknown_status")
        qs = qs.filter(status=status)
    if state:
        qs = qs.filter(state__iexact=state)
    if seller:
        qs = qs.filter(seller__username__iexact=seller)
    return qs.order_by("-created_at")


def remove_listing(listing, *, reason: str, actor, request=None) -> dict:
    """Take a listing off the marketplace without deleting the seller's record."""
    if not (reason or "").strip():
        raise AdminActionError(
            "Say why the listing is being removed - the seller sees this message.",
            code="reason_required",
        )
    if listing.status == ProduceListing.Status.REMOVED:
        raise AdminActionError("This listing is already removed.", code="already_removed")

    previous = listing.status
    listing.status = ProduceListing.Status.REMOVED
    listing.save(update_fields=["status", "updated_at"])

    _notify(
        listing.seller,
        "Your listing was removed by AgriSathi",
        f"'{listing.crop_name}' in {listing.location} was removed. Reason given: "
        f"{reason.strip()[:300]}. Ask for a review from the Support page.",
    )

    from audit.models import AuditEvent
    from audit.services import record

    record(
        AuditEvent.Action.LISTING_REMOVED,
        actor=actor,
        target=listing.seller,
        detail={
            "listing_id": listing.pk,
            "crop": listing.crop_name,
            "previous_status": previous,
            "reason": reason.strip()[:200],
        },
        request=request,
    )
    return {
        "id": listing.pk,
        "status": listing.status,
        "previous_status": previous,
        "seller": listing.seller.username,
        "reason": reason.strip()[:300],
        "note": "The listing is hidden from buyers; the record and its orders are intact.",
    }


def restore_listing(listing, *, reason: str = "", actor, request=None) -> dict:
    """Put a removed listing back on sale, in whatever state its demand actually left it."""
    if listing.status != ProduceListing.Status.REMOVED:
        raise AdminActionError("Only a removed listing can be restored.",
                               code="not_removed")
    if listing.available_quantity == 0:
        target = ProduceListing.Status.SOLD_OUT
    elif listing.reserved_quantity > 0:
        # Orders placed before the removal still reserve stock, so calling this "available"
        # would overstate what is left.
        target = ProduceListing.Status.PARTIALLY_SOLD
    else:
        target = ProduceListing.Status.AVAILABLE
    listing.status = target
    listing.save(update_fields=["status", "updated_at"])

    _notify(
        listing.seller,
        "Your listing is back on the marketplace",
        f"'{listing.crop_name}' is visible to buyers again"
        + (f" (reason: {reason.strip()[:200]})" if reason else "")
        + ".",
    )

    from audit.models import AuditEvent
    from audit.services import record

    record(
        AuditEvent.Action.LISTING_RESTORED,
        actor=actor,
        target=listing.seller,
        detail={"listing_id": listing.pk, "new_status": target,
                "reason": (reason or "")[:200]},
        request=request,
    )
    return {
        "id": listing.pk,
        "status": target,
        "seller": listing.seller.username,
        "note": "Sold out while removed, so restored as sold out."
        if target == ProduceListing.Status.SOLD_OUT
        else "Visible to buyers again.",
    }


def orders(*, search="", status="", buyer="", seller=""):
    qs = Order.objects.select_related("listing", "buyer", "seller")
    if search:
        qs = qs.filter(Q(listing__crop_name__icontains=search)
                       | Q(buyer__username__icontains=search)
                       | Q(seller__username__icontains=search))
    if status:
        if status not in Order.Status.values:
            raise AdminActionError(f"'{status}' is not an order state.", code="unknown_status")
        qs = qs.filter(status=status)
    if buyer:
        qs = qs.filter(buyer__username__iexact=buyer)
    if seller:
        qs = qs.filter(seller__username__iexact=seller)
    return qs.order_by("-created_at")


def cancel_order(order, *, reason: str, actor, request=None) -> dict:
    """Cancel a deal neither side can settle, writing the transition the order trail uses."""
    if not (reason or "").strip():
        raise AdminActionError(
            "A cancellation needs a reason; both parties are told why.", code="reason_required"
        )
    if order.status not in OPEN_ORDER_STATUSES:
        raise AdminActionError(
            f"An order already {order.get_status_display().lower()} cannot be cancelled here.",
            code="wrong_state",
        )
    previous = order.status
    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status", "updated_at"])
    OrderStatusEvent.objects.create(
        order=order, from_status=previous, to_status=Order.Status.CANCELLED, actor=actor
    )
    for party in {order.buyer_id: order.buyer, order.seller_id: order.seller}.values():
        _notify(
            party,
            f"Order #{order.pk} was cancelled by AgriSathi",
            f"The order for {order.quantity}{order.listing.unit} of "
            f"{order.listing.crop_name} was cancelled. Reason: {reason.strip()[:300]}.",
            category="order",
        )

    from audit.models import AuditEvent
    from audit.services import record

    record(
        AuditEvent.Action.ORDER_CANCELLED,
        actor=actor,
        detail={
            "order_id": order.pk,
            "previous_status": previous,
            "reason": reason.strip()[:200],
            "value": str(order.total),
        },
        request=request,
    )
    return {
        "id": order.pk,
        "status": order.status,
        "previous_status": previous,
        "reason": reason.strip()[:300],
        "payment_note": "AgriSathi records the deal only - no money moves through this system, "
                        "so no refund is issued here.",
    }


def bookings(*, search="", status="", equipment_owner=""):
    qs = Booking.objects.select_related("equipment", "renter", "equipment__owner")
    if search:
        qs = qs.filter(Q(equipment__name__icontains=search)
                       | Q(renter__username__icontains=search))
    if status:
        if status not in Booking.Status.values:
            raise AdminActionError(f"'{status}' is not a booking state.", code="unknown_status")
        qs = qs.filter(status=status)
    if equipment_owner:
        qs = qs.filter(equipment__owner__username__iexact=equipment_owner)
    return qs.order_by("-created_at")


def cancel_booking(booking, *, reason: str, actor, request=None) -> dict:
    """End a disputed rental. The provider and the renter are both told."""
    if not (reason or "").strip():
        raise AdminActionError("A cancellation needs a reason.", code="reason_required")
    if booking.status not in OPEN_BOOKING_STATUSES:
        raise AdminActionError(
            f"A {booking.get_status_display().lower()} booking cannot be cancelled here.",
            code="wrong_state",
        )
    previous = booking.status
    booking.status = Booking.Status.CANCELLED
    booking.save(update_fields=["status", "updated_at"])
    for party in {booking.renter_id: booking.renter,
                  booking.equipment.owner_id: booking.equipment.owner}.values():
        _notify(
            party,
            f"Booking for {booking.equipment.name} was cancelled",
            f"AgriSathi cancelled this rental. Reason: {reason.strip()[:300]}.",
            category="booking",
        )

    from audit.models import AuditEvent
    from audit.services import record

    record(
        AuditEvent.Action.BOOKING_CANCELLED,
        actor=actor,
        detail={
            "booking_id": booking.pk,
            "previous_status": previous,
            "equipment": booking.equipment.name,
            "reason": reason.strip()[:200],
        },
        request=request,
    )
    return {
        "id": booking.pk,
        "status": booking.status,
        "previous_status": previous,
        "reason": reason.strip()[:300],
    }


def disputes():
    """Open buyer-seller and rental complaints, read from the support queue that holds them.

    AgriSathi has no separate dispute table: a complaint against a trade is a support ticket
    in the order or booking category. Reading it here avoids inventing a duplicate model.
    """
    from support.models import Ticket

    return (
        Ticket.objects.select_related("requester", "assignee")
        .filter(
            category__in=[Ticket.Category.ORDER, Ticket.Category.BOOKING],
        )
        .exclude(status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED])
        .order_by("-priority", "created_at")
    )


def marketplace_counts() -> dict:
    """Headline numbers for the marketplace admin screen, all live."""
    open_orders = Order.objects.filter(status__in=OPEN_ORDER_STATUSES)
    return {
        "listings_total": ProduceListing.objects.count(),
        "listings_live": ProduceListing.objects.exclude(
            status=ProduceListing.Status.REMOVED).count(),
        "listings_removed": ProduceListing.objects.filter(
            status=ProduceListing.Status.REMOVED).count(),
        "orders_total": Order.objects.count(),
        "orders_open": open_orders.count(),
        "orders_open_value": float(
            round(open_orders.aggregate(s=Sum("total"))["s"] or 0, 2)),
        "bookings_total": Booking.objects.count(),
        "bookings_open": Booking.objects.filter(
            status__in=OPEN_BOOKING_STATUSES).count(),
    }
