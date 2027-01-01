"""Transporter workspace dashboard.

Every value is a live `Count`/`Sum` over this installation's own SQLite rows - the
vehicles the caller owns and the trips booked on them. Nothing is estimated, sampled or
pre-written: an account with no trips legitimately reads 0, and a sum over no rows is
reported as 0 rather than a nicer invented number.
"""
from __future__ import annotations

from django.db.models import Sum

from accounts.models import Role
from dashboards.registry import metric, register


def _money(total):
    """Two decimal places as a float - the same convention as `dashboards.services._money`."""
    return float(round(total or 0, 2))


@register(Role.TRANSPORTER)
def build(user, today):
    """Aggregates for the transporter who owns the vehicles.

    `today` is part of the registry contract (`build(user, today)`). Each metric below is
    a status aggregate over the transporter's own rows rather than a calendar-day window,
    so none of them narrows by date; the one exception is the focus list, which is ordered
    by `pickup_date` so the nearest pickup to be decided reads first.
    """
    from logistics import services
    from logistics.models import TransportRequest, Vehicle
    from notifications.models import Notification

    vehicles = Vehicle.objects.filter(owner=user)
    trips = TransportRequest.objects.filter(vehicle__owner=user)
    on_road = trips.filter(status__in=services.ON_ROAD_STATUSES)
    delivered = trips.filter(status=TransportRequest.Status.DELIVERED)
    waiting = trips.filter(status=TransportRequest.Status.REQUESTED)

    return {
        "metrics": [
            metric("vehicles", "Vehicles on rent", vehicles.count()),
            metric("available_vehicles", "Available today",
                   vehicles.filter(status=Vehicle.Status.AVAILABLE).count()),
            metric("maintenance_vehicles", "Under maintenance",
                   vehicles.filter(status=Vehicle.Status.MAINTENANCE).count()),
            metric("requests_waiting", "Requests to decide", waiting.count(),
                   "accept or reject them from Transport"),
            metric("active_trips", "Trips on the road", on_road.count()),
            metric("delivered_trips", "Trips delivered", delivered.count()),
            metric("freight_value", "Quoted value of delivered trips",
                   _money(delivered.aggregate(s=Sum("quoted_cost"))["s"]),
                   "quoted at the tariff stored on each trip - no money moves here"),
            metric("committed_tonnes", "Tonnes on open trips",
                   # Same two-decimal treatment as the money figure above.
                   _money(on_road.aggregate(s=Sum("quantity_tonnes"))["s"])),
            metric("unread_notifications", "Unread notifications",
                   Notification.objects.filter(user=user, is_read=False).count()),
        ],
        "focus": {
            "requests_waiting": [
                {
                    "id": row.id,
                    "cargo": row.cargo,
                    "requester": row.requester.username,
                    "vehicle": row.vehicle.name,
                    "pickup_location": row.pickup_location,
                    "drop_location": row.drop_location,
                    "pickup_date": row.pickup_date,
                    "quantity_tonnes": _money(row.quantity_tonnes),
                    "quoted_cost": _money(row.quoted_cost),
                }
                for row in waiting.select_related("requester", "vehicle")
                                  .order_by("pickup_date")[:5]
            ],
        },
    }
