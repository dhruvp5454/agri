"""Warehouse Operator dashboard.

Every number is a live SQL count or sum over the caller's own facilities and the
deposits made against them. A new operator with no rows legitimately gets zeros, and
`free_capacity` is the operator's total rated capacity minus the tonnes currently
inside, so it can only ever be as good as the stored data.

The registry contract passes `today` in; no metric here needs it, because occupancy is
decided by booking status (approved/stored), not by a date guess.
"""
from decimal import Decimal

from django.db.models import Sum

from accounts.models import Role
from dashboards.registry import metric, register

ZERO = Decimal("0.00")


def _round2(value):
    """Same convention as dashboards/services.py::_money - a real float at 2dp."""
    return float(round(value if value is not None else ZERO, 2))


@register(Role.WAREHOUSE)
def build(user, today):
    from notifications.models import Notification
    from warehouse.models import StorageBooking, StorageFacility
    from warehouse.services import OCCUPYING

    facilities = StorageFacility.objects.filter(owner=user)
    incoming = StorageBooking.objects.filter(facility__owner=user)
    occupying = incoming.filter(status__in=OCCUPYING)
    tonnes_stored = occupying.aggregate(s=Sum("quantity_tonnes"))["s"]
    rated_capacity = facilities.aggregate(s=Sum("capacity_tonnes"))["s"]
    released = incoming.filter(status=StorageBooking.Status.RELEASED)
    charges = released.aggregate(s=Sum("charges"))["s"]

    return {
        "metrics": [
            metric("facilities", "Storage sites", facilities.count()),
            metric("available_facilities", "Open for booking",
                   facilities.filter(status=StorageFacility.Status.AVAILABLE).count()),
            metric("maintenance_facilities", "Under maintenance",
                   facilities.filter(status=StorageFacility.Status.MAINTENANCE).count()),
            metric("requests_waiting", "Deposit requests to decide",
                   incoming.filter(status=StorageBooking.Status.REQUESTED).count(),
                   "approve or check them in"),
            metric("tonnes_stored", "Tonnes stored right now", _round2(tonnes_stored),
                   "approved and stored loads, summed from the booking rows"),
            metric("free_capacity", "Free capacity (tonnes)",
                   _round2((rated_capacity or ZERO) - (tonnes_stored or ZERO))),
            metric("released_bookings", "Loads released", released.count()),
            metric("storage_revenue", "Charges on released loads", _round2(charges),
                   "snapshots taken by the service at release time"),
            metric("unread_notifications", "Unread notifications",
                   Notification.objects.filter(user=user, is_read=False).count()),
        ],
        "focus": {
            "pending_deposits": [
                {
                    "id": row.id,
                    "commodity": row.commodity,
                    "depositor": row.depositor.username,
                    "quantity_tonnes": _round2(row.quantity_tonnes),
                    "deposit_date": row.deposit_date,
                    "facility": row.facility.name,
                }
                for row in incoming.filter(status=StorageBooking.Status.REQUESTED)
                                  .select_related("facility", "depositor")
                                  .order_by("deposit_date")[:5]
            ],
        },
    }
