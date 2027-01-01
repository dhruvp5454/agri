"""Order state machine + stock-aware creation, all inside DB transactions.

SQLite (dev) does not honour SELECT ... FOR UPDATE, and Django's queryset
would raise NotSupportedError there, so locking is applied only when the
active backend supports it.
"""
from decimal import Decimal

from django.db import connection, transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from notifications.services import notify
from orders.models import PAYMENT_NOTE, Order, OrderStatusEvent

# Allowed transitions, enforced server-side.
TRANSITIONS = {
    Order.Status.PENDING: {Order.Status.ACCEPTED, Order.Status.REJECTED, Order.Status.CANCELLED},
    Order.Status.ACCEPTED: {Order.Status.COMPLETED},
    Order.Status.REJECTED: set(),
    Order.Status.COMPLETED: set(),
    Order.Status.CANCELLED: set(),
}

SELLER_ACTIONS = {Order.Status.ACCEPTED, Order.Status.REJECTED, Order.Status.COMPLETED}
BUYER_ACTIONS = {Order.Status.CANCELLED}


def _lock(model, **kwargs):
    qs = model.objects.filter(**kwargs)
    if connection.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs


def _reserved_on_listing(listing, exclude_order_id=None):
    from django.db.models import Sum

    qs = Order.objects.filter(
        listing=listing,
        status__in=[Order.Status.PENDING, Order.Status.ACCEPTED, Order.Status.COMPLETED],
    )
    if exclude_order_id:
        qs = qs.exclude(pk=exclude_order_id)
    return qs.aggregate(total=Sum("quantity"))["total"] or Decimal("0")


@transaction.atomic
def create_order(*, listing_id, buyer, quantity, message="", delivery_address=None):
    """Validate stock/participant rules under a listing row lock, then create."""
    from marketplace.models import ProduceListing

    listing_row = _lock(ProduceListing, pk=listing_id).first()
    if listing_row is None:
        raise ValidationError({"listing": "Listing not found."})
    if buyer.is_authenticated and listing_row.seller_id == buyer.pk:
        raise ValidationError({"buyer": "You cannot order your own listing."})
    if listing_row.status != ProduceListing.Status.AVAILABLE:
        raise ValidationError({"listing": "This listing is not available for new orders."})

    reserved = _reserved_on_listing(listing_row)
    available = listing_row.quantity - reserved
    if available < 0:
        available = Decimal("0")
    if quantity > available:
        raise ValidationError({
            "quantity": f"Only {available}{listing_row.unit} currently available "
                        f"(listing {listing_row.quantity}{listing_row.unit}, "
                        f"{reserved} already reserved)."
        })

    order = Order.objects.create(
        listing=listing_row,
        buyer=buyer,
        seller=listing_row.seller,
        quantity=quantity,
        agreed_unit_price=listing_row.price_per_unit,
        total=(quantity * listing_row.price_per_unit).quantize(Decimal("0.01")),
        status=Order.Status.PENDING,
        buyer_message=message,
        delivery_address=delivery_address,
        delivery_name=delivery_address.recipient_name if delivery_address else "",
        delivery_phone=delivery_address.phone if delivery_address else "",
        delivery_address_text=delivery_address.full_address if delivery_address else "",
    )
    OrderStatusEvent.objects.create(
        order=order, from_status="", to_status=Order.Status.PENDING, actor=buyer
    )
    notify(
        listing_row.seller,
        title=f"New order request for {listing_row.crop_name}",
        message=f"{buyer.username} wants {order.quantity}{listing_row.unit} at "
                f"Rs {order.agreed_unit_price}/{listing_row.unit}. {PAYMENT_NOTE}",
        category="order",
        link="/orders",
    )
    return order


@transaction.atomic
def transition(order_id, to_status, actor):
    """Apply a legal status transition with audit event + counterparty notify."""
    order = _lock(Order, pk=order_id).select_related("listing", "buyer", "seller").first()
    if order is None:
        raise ValidationError({"order": "Order not found."})

    if to_status in SELLER_ACTIONS and order.seller_id != actor.pk:
        raise PermissionDenied("Only the seller can perform this action.")
    if to_status in BUYER_ACTIONS and order.buyer_id != actor.pk:
        raise PermissionDenied("Only the buyer can cancel an order.")

    if to_status not in TRANSITIONS[order.status]:
        raise ValidationError({
            "status": f"Cannot move order from '{order.status}' to '{to_status}'."
        })

    if to_status == Order.Status.ACCEPTED:
        from marketplace.models import ProduceListing

        listing_row = _lock(ProduceListing, pk=order.listing_id).first()
        if listing_row.status in (ProduceListing.Status.SOLD_OUT, ProduceListing.Status.REMOVED):
            raise ValidationError({
                "status": f"Listing is '{listing_row.status}' - cannot accept more stock."
            })
        others = _reserved_on_listing(listing_row, exclude_order_id=order.pk)
        if listing_row.quantity - others < order.quantity:
            raise ValidationError({
                "status": "Available stock no longer covers this order."
            })

    from_status = order.status
    order.status = to_status
    order.save(update_fields=["status", "updated_at"])
    OrderStatusEvent.objects.create(order=order, from_status=from_status,
                                    to_status=to_status, actor=actor)

    messages = {
        Order.Status.ACCEPTED: (order.buyer, "Order accepted",
                                f"{order.seller.username} accepted your order for "
                                f"{order.quantity}{order.listing.unit}."),
        Order.Status.REJECTED: (order.buyer, "Order rejected",
                                f"{order.seller.username} rejected your order."),
        Order.Status.COMPLETED: (order.buyer, "Order completed",
                                 f"Delivery recorded for {order.quantity}"
                                 f"{order.listing.unit} of {order.listing.crop_name}. "
                                 f"{PAYMENT_NOTE}"),
        Order.Status.CANCELLED: (order.seller, "Order cancelled",
                                 f"{order.buyer.username} cancelled their order."),
    }
    target, title, body = messages[to_status]
    notify(target, title=title, message=body, category="order", link="/orders")
    return order
