"""Storage bookings with real capacity maths.

Capacity rule: a facility holds ``capacity_tonnes``; every booking whose status is
approved or stored occupies its ``quantity_tonnes``. An open request reserves nothing,
so it never blocks anyone until the operator approves it - and approval re-checks the
space under a row lock, because two requests approved seconds apart may not both fit.

Charges are a snapshot written at release time from the dates and the rate stored on
the rows. Nothing is invoiced or marked paid: AgriSathi only records the figure the
installation's own data implies.
"""
from decimal import Decimal

from django.db import connection, transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.services import is_platform_admin
from notifications.services import notify
from warehouse.models import StorageBooking, StorageFacility

TRANSITIONS = {
    StorageBooking.Status.REQUESTED: {StorageBooking.Status.APPROVED,
                                      StorageBooking.Status.REJECTED,
                                      StorageBooking.Status.CANCELLED},
    StorageBooking.Status.APPROVED: {StorageBooking.Status.STORED,
                                     StorageBooking.Status.CANCELLED},
    StorageBooking.Status.STORED: {StorageBooking.Status.RELEASED},
    StorageBooking.Status.RELEASED: set(),
    StorageBooking.Status.REJECTED: set(),
    StorageBooking.Status.CANCELLED: set(),
}

# SQL twin of StorageBooking.is_occupying_space, for aggregates.
OCCUPYING = [StorageBooking.Status.APPROVED, StorageBooking.Status.STORED]

ZERO_TONNES = Decimal("0.00")
CENTS = Decimal("0.01")


def as_tonnes(value):
    """Model fields keep their 2dp, but a SQL SUM on SQLite comes back as 6 or 3.9.

    Every tonne figure this app shows or compares is put through here so the numbers a
    person reads match the numbers the row stores. No value is invented: 6 becomes 6.00.
    """
    return Decimal(str(value)).quantize(CENTS)


def _lock(model, **kwargs):
    qs = model.objects.filter(**kwargs)
    if connection.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs


def occupying_tonnes(facility):
    """Tonnes currently inside this facility, summed in SQL over approved+stored rows."""
    used = (StorageBooking.objects
            .filter(facility_id=facility.pk, status__in=OCCUPYING)
            .aggregate(s=Sum("quantity_tonnes"))["s"])
    return as_tonnes(used) if used is not None else ZERO_TONNES


def facility_usage(facility):
    """Live occupancy numbers for one facility. Count-only for other people's rows."""
    used = occupying_tonnes(facility)
    return {
        "used_tonnes": used,
        "capacity_tonnes": facility.capacity_tonnes,
        "free_tonnes": facility.capacity_tonnes - used,
    }


def _check_capacity(facility, quantity_tonnes):
    used = occupying_tonnes(facility)
    if used + quantity_tonnes > facility.capacity_tonnes:
        raise ValidationError({
            "quantity_tonnes": (
                f"{facility.name} has {facility.capacity_tonnes} t of space, "
                f"{used} t is already stored, leaving {facility.capacity_tonnes - used} t free. "
                f"Cannot accept {quantity_tonnes} t."
            )
        })


def _bad_transition(booking, to_status):
    return ValidationError({
        "status": f"Cannot move storage booking from '{booking.status}' to '{to_status}'."
    })


def _facility_manager(booking, actor, verb):
    if booking.facility.owner_id != actor.pk and not is_platform_admin(actor):
        raise PermissionDenied(
            f"Only the facility owner or an AgriSathi administrator can {verb} a deposit."
        )


@transaction.atomic
def book_storage(*, depositor, facility_id, commodity, quantity_tonnes, deposit_date,
                 expected_release_date=None, message=""):
    facility = StorageFacility.objects.filter(pk=facility_id).first()
    if facility is None:
        raise ValidationError({"facility": "Storage facility not found."})
    if facility.status != StorageFacility.Status.AVAILABLE:
        raise ValidationError({"facility": "This facility is not open for deposits right now."})
    today = timezone.localdate()
    if deposit_date < today:
        raise ValidationError({"deposit_date": "Deposit must be today or later."})
    if expected_release_date and expected_release_date < deposit_date:
        raise ValidationError({
            "expected_release_date": "Expected release cannot be before the deposit date."
        })
    quantity_tonnes = Decimal(str(quantity_tonnes))
    # Honest at request time: only loads already occupying space reduce what is free.
    _check_capacity(facility, quantity_tonnes)

    booking = StorageBooking.objects.create(
        depositor=depositor, facility=facility, commodity=commodity,
        quantity_tonnes=quantity_tonnes, deposit_date=deposit_date,
        expected_release_date=expected_release_date, message=message,
        status=StorageBooking.Status.REQUESTED,
    )
    notify(
        facility.owner,
        title=f"Deposit request at {facility.name}",
        message=f"{depositor.username} wants to store {quantity_tonnes} t of {commodity} "
                f"from {deposit_date}. {facility_usage(facility)['free_tonnes']} t free "
                f"of {facility.capacity_tonnes} t.",
        category="booking", link="/storage/bookings",
    )
    return booking


@transaction.atomic
def approve_booking(booking_id, actor):
    booking = _lock(StorageBooking, pk=booking_id).select_related("facility", "depositor").first()
    if booking is None:
        raise ValidationError({"booking": "Storage booking not found."})
    _facility_manager(booking, actor, "approve")
    if StorageBooking.Status.APPROVED not in TRANSITIONS[booking.status]:
        raise _bad_transition(booking, StorageBooking.Status.APPROVED)
    # Re-check space under the lock: approvals landing together can overfill a site.
    _check_capacity(booking.facility, booking.quantity_tonnes)
    booking.status = StorageBooking.Status.APPROVED
    booking.save(update_fields=["status", "updated_at"])
    notify(booking.depositor, title="Deposit approved",
           message=f"{actor.username} approved storing {booking.quantity_tonnes} t of "
                   f"{booking.commodity} at {booking.facility.name} from "
                   f"{booking.deposit_date}.",
           category="booking", link="/storage/bookings")
    return booking


@transaction.atomic
def reject_booking(booking_id, actor):
    booking = _lock(StorageBooking, pk=booking_id).select_related("facility", "depositor").first()
    if booking is None:
        raise ValidationError({"booking": "Storage booking not found."})
    _facility_manager(booking, actor, "reject")
    if StorageBooking.Status.REJECTED not in TRANSITIONS[booking.status]:
        raise _bad_transition(booking, StorageBooking.Status.REJECTED)
    booking.status = StorageBooking.Status.REJECTED
    booking.save(update_fields=["status", "updated_at"])
    notify(booking.depositor, title="Deposit request rejected",
           message=f"{booking.facility.name} rejected your request to store "
                   f"{booking.quantity_tonnes} t of {booking.commodity}.",
           category="booking", link="/storage/bookings")
    return booking


@transaction.atomic
def check_in_booking(booking_id, actor):
    """Approved load is physically received: approved -> stored."""
    booking = _lock(StorageBooking, pk=booking_id).select_related("facility", "depositor").first()
    if booking is None:
        raise ValidationError({"booking": "Storage booking not found."})
    _facility_manager(booking, actor, "check in")
    if StorageBooking.Status.STORED not in TRANSITIONS[booking.status]:
        raise _bad_transition(booking, StorageBooking.Status.STORED)
    booking.status = StorageBooking.Status.STORED
    booking.save(update_fields=["status", "updated_at"])
    notify(booking.depositor, title="Produce received into storage",
           message=f"{booking.quantity_tonnes} t of {booking.commodity} was checked in at "
                   f"{booking.facility.name} on {timezone.localdate()}.",
           category="booking", link="/storage/bookings")
    return booking


@transaction.atomic
def release_booking(booking_id, actor):
    """stored -> released, snapshotting days and charges from the stored values."""
    booking = _lock(StorageBooking, pk=booking_id).select_related("facility", "depositor").first()
    if booking is None:
        raise ValidationError({"booking": "Storage booking not found."})
    _facility_manager(booking, actor, "release")
    if StorageBooking.Status.RELEASED not in TRANSITIONS[booking.status]:
        raise _bad_transition(booking, StorageBooking.Status.RELEASED)
    release_date = timezone.localdate()
    storage_days = max((release_date - booking.deposit_date).days + 1, 1)
    charges = (booking.facility.rate_per_tonne_day * booking.quantity_tonnes
               * Decimal(storage_days)).quantize(CENTS)
    booking.status = StorageBooking.Status.RELEASED
    booking.actual_release_date = release_date
    booking.storage_days = storage_days
    booking.charges = charges
    booking.save(update_fields=["status", "actual_release_date", "storage_days", "charges",
                                "updated_at"])
    notify(booking.depositor, title=f"Load released from {booking.facility.name}",
           message=f"{booking.quantity_tonnes} t of {booking.commodity} was released on "
                   f"{release_date} after {storage_days} storage day(s). Computed charges: "
                   f"Rs {charges} at Rs {booking.facility.rate_per_tonne_day} per tonne-day. "
                   f"Payment is settled directly with the facility.",
           category="booking", link="/storage/bookings")
    return booking


@transaction.atomic
def cancel_booking(booking_id, actor):
    booking = _lock(StorageBooking, pk=booking_id).select_related("facility", "depositor").first()
    if booking is None:
        raise ValidationError({"booking": "Storage booking not found."})
    if booking.depositor_id != actor.pk:
        raise PermissionDenied("Only the depositor can cancel a storage request.")
    was_occupying = booking.is_occupying_space
    if StorageBooking.Status.CANCELLED not in TRANSITIONS[booking.status]:
        raise _bad_transition(booking, StorageBooking.Status.CANCELLED)
    booking.status = StorageBooking.Status.CANCELLED
    booking.save(update_fields=["status", "updated_at"])
    usage = facility_usage(booking.facility)
    freed = (f" {booking.quantity_tonnes} t of space is free again "
             f"({usage['free_tonnes']} t of {usage['capacity_tonnes']} t total)."
             if was_occupying else "")
    notify(booking.facility.owner, title="Deposit request cancelled",
           message=f"{actor.username} cancelled the deposit of {booking.quantity_tonnes} t of "
                   f"{booking.commodity} at {booking.facility.name}." + freed,
           category="booking", link="/storage/bookings")
    return booking
