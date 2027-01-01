"""Booking creation + approval with hard overlap protection.

Overlap rule: two APPROVED (or completed, i.e. previously approved) bookings
for the same equipment may not share any calendar day. Pending *requests*
never block anything until they are approved. All checks run inside a
transaction with row locks where the backend supports them.
"""
from datetime import timedelta
from decimal import Decimal

from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from equipment.models import Booking, Equipment
from notifications.services import notify

TRANSITIONS = {
    Booking.Status.REQUESTED: {Booking.Status.APPROVED, Booking.Status.REJECTED,
                               Booking.Status.CANCELLED},
    Booking.Status.APPROVED: {Booking.Status.COMPLETED, Booking.Status.CANCELLED},
    Booking.Status.REJECTED: set(),
    Booking.Status.COMPLETED: set(),
    Booking.Status.CANCELLED: set(),
}

# A confirmed booking blocks overlaps; an open request does not.
CONFIRMED_STATUSES = [Booking.Status.APPROVED, Booking.Status.COMPLETED]


def _lock(model, **kwargs):
    qs = model.objects.filter(**kwargs)
    if connection.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs


def conflicting_bookings(equipment_id, start_date, end_date, exclude_booking_id=None):
    qs = Booking.objects.filter(
        equipment_id=equipment_id,
        status__in=CONFIRMED_STATUSES,
        start_date__lte=end_date,
        end_date__gte=start_date,
    )
    if exclude_booking_id:
        qs = qs.exclude(pk=exclude_booking_id)
    return list(qs)


@transaction.atomic
def create_booking(*, equipment_id, renter, start_date, end_date, message=""):
    equipment = Equipment.objects.filter(pk=equipment_id).first()
    if equipment is None:
        raise ValidationError({"equipment": "Equipment not found."})
    if equipment.status != Equipment.Status.AVAILABLE:
        raise ValidationError({"equipment": "This equipment is not available for booking."})
    if start_date < timezone.localdate():
        raise ValidationError({"start_date": "Rental must start today or later."})
    if end_date < start_date:
        raise ValidationError({"end_date": "End date cannot be before start date."})

    days = (end_date - start_date).days + 1
    quoted = (equipment.rental_price_per_day * days).quantize(Decimal("0.01"))
    booking = Booking.objects.create(
        equipment=equipment, renter=renter, start_date=start_date, end_date=end_date,
        quoted_total=quoted, status=Booking.Status.REQUESTED, message=message,
    )
    notify(
        equipment.owner,
        title=f"Booking request for {equipment.name}",
        message=f"{renter.username} requested {days} day(s), Rs {quoted} quoted.",
        category="booking", link="/bookings",
    )
    return booking


@transaction.atomic
def approve_booking(booking_id, actor):
    booking = _lock(Booking, pk=booking_id).select_related("equipment", "renter").first()
    if booking is None:
        raise ValidationError({"booking": "Booking not found."})
    if booking.equipment.owner_id != actor.pk:
        raise PermissionDenied("Only the equipment owner can approve bookings.")
    if booking.status != Booking.Status.REQUESTED:
        raise ValidationError({
            "status": f"Cannot move booking from '{booking.status}' to 'approved'."
        })
    # Re-check overlap under lock (two near-simultaneous approvals).
    conflicts = conflicting_bookings(
        booking.equipment_id, booking.start_date, booking.end_date,
        exclude_booking_id=booking.pk,
    )
    if conflicts:
        raise ValidationError("Conflicting confirmed booking exists for those dates.")
    booking.status = Booking.Status.APPROVED
    booking.save(update_fields=["status", "updated_at"])
    notify(booking.renter, title="Booking approved",
           message=f"{actor.username} approved your booking of "
                   f"{booking.equipment.name} ({booking.start_date} to {booking.end_date}).",
           category="booking", link="/bookings")
    return booking


def _simple_transition(booking_id, actor, to_status, *, owner_only):
    """reject/complete (owner) and cancel (renter) transitions."""
    with transaction.atomic():
        booking = _lock(Booking, pk=booking_id).select_related("equipment", "renter").first()
        if booking is None:
            raise ValidationError({"booking": "Booking not found."})
        if owner_only:
            if booking.equipment.owner_id != actor.pk:
                raise PermissionDenied(f"Only the equipment owner can {to_status} a booking.")
        else:
            if booking.renter_id != actor.pk:
                raise PermissionDenied(f"Only the renter can {to_status} a booking.")
        if to_status not in TRANSITIONS[booking.status]:
            raise ValidationError({
                "status": f"Cannot move booking from '{booking.status}' to '{to_status}'."
            })
        booking.status = to_status
        booking.save(update_fields=["status", "updated_at"])
        target = booking.renter if booking.equipment.owner_id == actor.pk else booking.equipment.owner
        notify(target, title=f"Booking {to_status}",
               message=f"Booking of {booking.equipment.name} "
                       f"({booking.start_date} to {booking.end_date}) was {to_status} "
                       f"by {actor.username}.",
               category="booking", link="/bookings")
        return booking


def reject_booking(booking_id, actor):
    return _simple_transition(booking_id, actor, Booking.Status.REJECTED, owner_only=True)


def complete_booking(booking_id, actor):
    return _simple_transition(booking_id, actor, Booking.Status.COMPLETED, owner_only=True)


def cancel_booking(booking_id, actor):
    return _simple_transition(booking_id, actor, Booking.Status.CANCELLED, owner_only=False)
