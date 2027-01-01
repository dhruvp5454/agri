"""Trip creation + the transport status machine.

Both sides of a trip are authorised here, in Django, on the locked row - never from a
claim in the request body. `TRANSITIONS` is the only legal status graph; an illegal move
is a ValidationError (400), and moving someone else's trip is a PermissionDenied (403).
The cancel-after-departure rule is a property of that graph: `in_transit` only leads to
`delivered`, so a departed trip can no longer be cancelled by anyone.

`quoted_cost` is computed from the vehicle's own published tariff at creation time. It is
a stored quote, not a payment: this app moves no money.
"""
from decimal import Decimal

from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.services import is_platform_admin
from logistics.models import TransportRequest, Vehicle
from notifications.services import notify

TRANSITIONS = {
    TransportRequest.Status.REQUESTED: {TransportRequest.Status.ACCEPTED,
                                        TransportRequest.Status.REJECTED,
                                        TransportRequest.Status.CANCELLED},
    TransportRequest.Status.ACCEPTED: {TransportRequest.Status.IN_TRANSIT,
                                       TransportRequest.Status.CANCELLED},
    TransportRequest.Status.IN_TRANSIT: {TransportRequest.Status.DELIVERED},
    TransportRequest.Status.DELIVERED: set(),
    TransportRequest.Status.CANCELLED: set(),
    TransportRequest.Status.REJECTED: set(),
}

# Still on somebody's plate: counted as open work, and never as a finished trip.
OPEN_STATUSES = [TransportRequest.Status.REQUESTED, TransportRequest.Status.ACCEPTED,
                 TransportRequest.Status.IN_TRANSIT]

# Committed capacity - accepted or rolling, but not yet delivered.
ON_ROAD_STATUSES = [TransportRequest.Status.ACCEPTED, TransportRequest.Status.IN_TRANSIT]


def _lock(model, **kwargs):
    qs = model.objects.filter(**kwargs)
    if connection.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs


def quote_cost(vehicle, distance_km=None):
    """The vehicle's own tariff for this trip, quantized to paise.

    With no distance the owner has only published a fixed trip charge, so that is what
    the quote holds; nothing is guessed about the route.
    """
    if distance_km is None:
        return vehicle.base_per_trip.quantize(Decimal("0.01"))
    return (vehicle.base_per_trip + vehicle.rate_per_km * Decimal(str(distance_km))
            ).quantize(Decimal("0.01"))


@transaction.atomic
def create_request(*, requester, vehicle_id, cargo, quantity_tonnes, pickup_location,
                   drop_location, pickup_date, distance_km=None, delivery_by=None,
                   farm=None, message=""):
    vehicle = Vehicle.objects.filter(pk=vehicle_id).first()
    if vehicle is None:
        raise ValidationError({"vehicle": "Vehicle not found."})
    if vehicle.status != Vehicle.Status.AVAILABLE:
        raise ValidationError({"vehicle": "This vehicle is under maintenance, "
                                          "so it cannot take a trip."})

    quantity = Decimal(str(quantity_tonnes))
    if quantity > vehicle.capacity_tonnes:
        raise ValidationError({
            "quantity_tonnes": f"{quantity} t of {cargo} will not fit in {vehicle.name}, "
                               f"whose registered capacity is {vehicle.capacity_tonnes} t."
        })
    if pickup_date < timezone.localdate():
        raise ValidationError({"pickup_date": "Pickup must be today or later."})
    if delivery_by is not None and delivery_by < pickup_date:
        raise ValidationError({"delivery_by": "Delivery date cannot be before pickup date."})
    if farm is not None and farm.owner_id != requester.pk:
        raise ValidationError({"farm": "Link one of your own farms."})

    quoted_cost = quote_cost(vehicle, distance_km)
    trip = TransportRequest.objects.create(
        requester=requester, vehicle=vehicle, farm=farm, cargo=cargo,
        quantity_tonnes=quantity, pickup_location=pickup_location,
        drop_location=drop_location, distance_km=distance_km, quoted_cost=quoted_cost,
        pickup_date=pickup_date, delivery_by=delivery_by,
        status=TransportRequest.Status.REQUESTED, message=message,
    )
    notify(
        vehicle.owner,
        title=f"Trip request for {vehicle.name}",
        message=f"{requester.username} wants {quantity} t of {cargo} carried "
                f"{pickup_location} to {drop_location} on {pickup_date}. "
                f"Quoted Rs {quoted_cost}.",
        category="booking", link="/transport/trips",
    )
    return trip


def _move(request_id, actor, to_status, *, owner_side, permission_message):
    """One locked, authorised transition of the status graph."""
    trip = (_lock(TransportRequest, pk=request_id)
            .select_related("vehicle", "vehicle__owner", "requester").first())
    if trip is None:
        raise ValidationError({"request": "Transport request not found."})
    is_owner = trip.vehicle.owner_id == actor.pk
    if owner_side:
        if not (is_owner or is_platform_admin(actor)):
            raise PermissionDenied(permission_message)
    elif not (trip.requester_id == actor.pk or is_platform_admin(actor)):
        raise PermissionDenied(permission_message)

    if to_status not in TRANSITIONS[trip.status]:
        raise ValidationError({
            "status": f"Cannot move this trip from '{trip.status}' to '{to_status}'."
        })

    trip.status = to_status
    trip.save(update_fields=["status", "updated_at"])
    # The actor tells the other side of the row; an administrator's decision is
    # reported to whichever party did not make it.
    target = trip.requester if is_owner else trip.vehicle.owner
    notify(target, title=f"Transport request {to_status}",
           message=f"{actor.username} moved your trip for {trip.cargo} "
                   f"({trip.pickup_location} to {trip.drop_location}, {trip.pickup_date}) "
                   f"to {to_status}. Quoted Rs {trip.quoted_cost}.",
           category="booking", link="/transport/trips")
    return trip


@transaction.atomic
def accept_request(request_id, actor):
    return _move(request_id, actor, TransportRequest.Status.ACCEPTED, owner_side=True,
                 permission_message="Only the vehicle owner can accept this trip.")


@transaction.atomic
def reject_request(request_id, actor):
    return _move(request_id, actor, TransportRequest.Status.REJECTED, owner_side=True,
                 permission_message="Only the vehicle owner can reject this trip.")


@transaction.atomic
def start_trip(request_id, actor):
    return _move(request_id, actor, TransportRequest.Status.IN_TRANSIT, owner_side=True,
                 permission_message="Only the vehicle owner can send this trip off.")


@transaction.atomic
def deliver_trip(request_id, actor):
    return _move(request_id, actor, TransportRequest.Status.DELIVERED, owner_side=True,
                 permission_message="Only the vehicle owner can mark this trip delivered.")


@transaction.atomic
def cancel_request(request_id, actor):
    return _move(request_id, actor, TransportRequest.Status.CANCELLED, owner_side=False,
                 permission_message="Only the requester can cancel this trip.")
