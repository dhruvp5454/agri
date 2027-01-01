from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models

from core.models import TimeStampedModel


class StorageFacility(TimeStampedModel):
    """Godown / cold storage space a warehouse operator offers to farmers."""

    class FacilityType(models.TextChoices):
        AMBIENT = "ambient", "Ambient"
        COLD = "cold", "Cold storage"
        HERMETIC = "hermetic", "Hermetic"
        GRAIN_SILO = "grain_silo", "Grain silo"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        MAINTENANCE = "maintenance", "Under maintenance"

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="storage_facilities")
    name = models.CharField(max_length=150)
    location = models.CharField(max_length=200)
    state = models.CharField(max_length=100)
    facility_type = models.CharField(max_length=20, choices=FacilityType.choices)
    capacity_tonnes = models.DecimalField(max_digits=8, decimal_places=2,
                                          validators=[MinValueValidator(Decimal("0.01"))])
    rate_per_tonne_day = models.DecimalField(max_digits=8, decimal_places=2,
                                             validators=[MinValueValidator(Decimal("0.01"))])
    power_backup_hours = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True,
                                             help_text="Hours the site can hold power through an "
                                                       "outage. Left empty when the operator has "
                                                       "not measured it.")
    certification = models.CharField(max_length=120, blank=True,
                                     help_text="Licence or food-safety number the operator declares. "
                                               "AgriSathi does not verify it.")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["state", "facility_type"]),
                   models.Index(fields=["status"])]

    def __str__(self):
        return f"{self.name} ({self.facility_type}) - {self.owner.username}"


class StorageBooking(TimeStampedModel):
    """One deposit of a farmer's produce against a StorageFacility.

    Charges and storage days are snapshotted by the service when the load is released,
    from the dates and the rate actually stored on the rows.
    """

    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        APPROVED = "approved", "Approved"
        STORED = "stored", "Stored"
        RELEASED = "released", "Released"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    depositor = models.ForeignKey(User, on_delete=models.CASCADE, related_name="storage_bookings")
    facility = models.ForeignKey(StorageFacility, on_delete=models.CASCADE, related_name="bookings")
    commodity = models.CharField(max_length=100,
                                 help_text="What is being stored, as written by the depositor.")
    quantity_tonnes = models.DecimalField(max_digits=7, decimal_places=2,
                                          validators=[MinValueValidator(Decimal("0.01"))])
    deposit_date = models.DateField()
    expected_release_date = models.DateField(null=True, blank=True)
    actual_release_date = models.DateField(null=True, blank=True)
    storage_days = models.PositiveIntegerField(null=True, blank=True)
    charges = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REQUESTED)
    message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["facility", "status"]),
                   models.Index(fields=["depositor", "status"])]

    def __str__(self):
        return (f"Deposit #{self.pk} {self.commodity} {self.quantity_tonnes}t "
                f"at {self.facility.name} ({self.status})")

    @property
    def is_occupying_space(self):
        """True while the load physically sits in the facility (approved or stored).

        A request that has not been approved yet reserves nothing, and a released,
        rejected or cancelled load has left. Same rule as ``services.OCCUPYING``.
        """
        return self.status in (StorageBooking.Status.APPROVED, StorageBooking.Status.STORED)
