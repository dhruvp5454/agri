from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

from core.models import TimeStampedModel


class Crop(TimeStampedModel):
    class Season(models.TextChoices):
        KHARIF = "kharif", "Kharif"
        RABI = "rabi", "Rabi"
        ZAYED = "zayed", "Zayed (Summer)"
        PERENNIAL = "perennial", "Perennial"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        ACTIVE = "active", "Active"
        HARVESTED = "harvested", "Harvested"
        CANCELLED = "cancelled", "Cancelled"

    farm = models.ForeignKey("farms.Farm", on_delete=models.CASCADE, related_name="crops")
    crop_name = models.CharField(max_length=100)
    variety = models.CharField(max_length=100, blank=True)
    season = models.CharField(max_length=12, choices=Season.choices, default=Season.KHARIF)
    planted_date = models.DateField(null=True, blank=True)
    expected_harvest_date = models.DateField(null=True, blank=True)
    harvested_date = models.DateField(null=True, blank=True)
    area = models.DecimalField(
        max_digits=12, decimal_places=3, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0.001"))],
        help_text="Cultivated area. Uses the farm unit unless area_unit is set.",
    )
    area_unit = models.CharField(max_length=10, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["farm", "status"]),
            models.Index(fields=["expected_harvest_date"]),
        ]

    def __str__(self):
        return f"{self.crop_name} @ {self.farm.name}"
