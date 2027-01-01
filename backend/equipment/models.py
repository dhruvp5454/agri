from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models

from core.models import TimeStampedModel


class Equipment(TimeStampedModel):
    """Farm equipment offered for rent by its owner."""

    class Category(models.TextChoices):
        TRACTOR = "tractor", "Tractor"
        POWER_TILLER = "power_tiller", "Power Tiller"
        SPRAYER = "sprayer", "Sprayer"
        PUMP = "pump", "Pump"
        HARVESTER = "harvester", "Harvester"
        DRIP_KIT = "drip_kit", "Drip Kit"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        MAINTENANCE = "maintenance", "Under Maintenance"

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="equipment_items")
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=Category.choices)
    rental_price_per_day = models.DecimalField(max_digits=12, decimal_places=2,
                                               validators=[MinValueValidator(Decimal("0.01"))])
    deposit = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                  validators=[MinValueValidator(0)])
    location = models.CharField(max_length=200)
    state = models.CharField(max_length=100)
    available_from = models.DateField(null=True, blank=True)
    available_to = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices,
                              default=Status.AVAILABLE)
    photo = models.FileField(upload_to="equipment/", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["category", "status"]),
                   models.Index(fields=["state", "status"])]

    def __str__(self):
        return f"{self.name} ({self.category}) - {self.owner.username}"


class Booking(TimeStampedModel):
    """Rental request against an Equipment. Approval enforces date-overlap
    uniqueness against confirmed (approved) bookings."""

    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE, related_name="bookings")
    renter = models.ForeignKey(User, on_delete=models.CASCADE, related_name="equipment_bookings")
    start_date = models.DateField()
    end_date = models.DateField()
    quoted_total = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=12, choices=Status.choices,
                              default=Status.REQUESTED)
    message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["equipment", "status", "start_date"])]

    def __str__(self):
        return f"Booking #{self.pk} {self.equipment.name} {self.start_date}..{self.end_date}"

    @property
    def total_days(self):
        """Inclusive rental days; the quoted_total snapshot uses this at creation."""
        if not self.start_date or not self.end_date:
            return None
        return (self.end_date - self.start_date).days + 1


class MaintenanceRecord(TimeStampedModel):
    """A service or repair entry the equipment owner keeps for one machine."""

    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE,
                                  related_name="maintenance_records")
    performed_on = models.DateField()
    description = models.TextField()
    cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                               validators=[MinValueValidator(0)])
    completed = models.BooleanField(default=True)

    class Meta:
        ordering = ["-performed_on", "-created_at"]
        indexes = [models.Index(fields=["equipment", "-performed_on"])]

    def __str__(self):
        return f"{self.equipment.name} service on {self.performed_on}"


class EquipmentReview(TimeStampedModel):
    """One review per completed booking, written by the renter."""

    booking = models.OneToOneField(Booking, on_delete=models.CASCADE,
                                   related_name="review")
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE,
                                  related_name="reviews")
    renter = models.ForeignKey(User, on_delete=models.CASCADE,
                               related_name="equipment_reviews_written")
    owner = models.ForeignKey(User, on_delete=models.CASCADE,
                              related_name="equipment_reviews_received")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    comment = models.TextField(blank=True)
    provider_reply = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["equipment", "-created_at"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5),
                                   name="equipment_review_rating_1_5")
        ]

    def __str__(self):
        return f"{self.rating}/5 on booking #{self.booking_id}"
