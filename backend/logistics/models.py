"""Transport & logistics: vehicles a transporter hires out, and the trips booked on them."""
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models

from core.models import TimeStampedModel


class Vehicle(TimeStampedModel):
    """Goods vehicle offered for hire by its owner."""

    class Category(models.TextChoices):
        TRACTOR_TRAILER = "tractor_trailer", "Tractor Trailer"
        PICKUP = "pickup", "Pickup"
        LCV = "lcv", "Light Commercial Vehicle"
        HV = "hv", "Heavy Vehicle"
        REEFER = "reefer", "Reefer"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        MAINTENANCE = "maintenance", "Under Maintenance"

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="vehicles")
    name = models.CharField(max_length=120)
    registration_no = models.CharField(max_length=40, unique=True)
    category = models.CharField(max_length=20, choices=Category.choices)
    capacity_tonnes = models.DecimalField(max_digits=7, decimal_places=2,
                                          validators=[MinValueValidator(Decimal("0.01"))])
    rate_per_km = models.DecimalField(max_digits=8, decimal_places=2,
                                      validators=[MinValueValidator(Decimal("0.01"))])
    base_per_trip = models.DecimalField(max_digits=10, decimal_places=2,
                                        default=Decimal("0.00"),
                                        validators=[MinValueValidator(Decimal("0.00"))])
    home_location = models.CharField(max_length=200)
    home_state = models.CharField(max_length=100)
    status = models.CharField(max_length=20, choices=Status.choices,
                              default=Status.AVAILABLE)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["home_state", "status"]),
                   models.Index(fields=["category", "status"])]

    def __str__(self):
        return f"{self.name} ({self.category}) - {self.owner.username}"


class TransportRequest(TimeStampedModel):
    """A trip requested against a Vehicle.

    `quoted_cost` is a snapshot of the owner's published tariff taken at creation
    (base_per_trip + rate_per_km x distance_km when the distance is known); it is a
    quote for the two parties, not a record of money moving.
    """

    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        ACCEPTED = "accepted", "Accepted"
        IN_TRANSIT = "in_transit", "In Transit"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"
        REJECTED = "rejected", "Rejected"

    requester = models.ForeignKey(User, on_delete=models.CASCADE,
                                  related_name="transport_requests")
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE,
                                related_name="transport_requests")
    farm = models.ForeignKey("farms.Farm", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="transport_requests")
    cargo = models.CharField(max_length=200)
    quantity_tonnes = models.DecimalField(max_digits=7, decimal_places=2,
                                          validators=[MinValueValidator(Decimal("0.01"))])
    pickup_location = models.CharField(max_length=200)
    drop_location = models.CharField(max_length=200)
    distance_km = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True,
                                      validators=[MinValueValidator(Decimal("0.00"))])
    quoted_cost = models.DecimalField(max_digits=12, decimal_places=2)
    pickup_date = models.DateField()
    delivery_by = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices,
                              default=Status.REQUESTED)
    message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["vehicle", "status", "pickup_date"]),
                   models.Index(fields=["requester", "status"])]

    def __str__(self):
        return f"Trip #{self.pk} {self.cargo} on {self.vehicle.registration_no}"
