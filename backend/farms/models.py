from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

from core.models import TimeStampedModel


class Farm(TimeStampedModel):
    class SoilType(models.TextChoices):
        LOAMY = "loamy", "Loamy"
        CLAY = "clay", "Clay"
        SANDY = "sandy", "Sandy"
        SILTY = "silty", "Silty"
        RED = "red", "Red"
        BLACK = "black", "Black (Regur)"
        ALLUVIAL = "alluvial", "Alluvial"
        LATERITE = "laterite", "Laterite"
        OTHER = "other", "Other"

    class AreaUnit(models.TextChoices):
        ACRE = "acre", "Acre"
        HECTARE = "hectare", "Hectare"
        GUNTHA = "guntha", "Guntha"
        BIGHA = "bigha", "Bigha"
        GROUND = "ground", "Ground"
        CENT = "cent", "Cent"

    class Irrigation(models.TextChoices):
        CANAL = "canal", "Canal"
        BOREWELL = "borewell", "Borewell / Tube well"
        Drip = "drip", "Drip"
        SPRINKLER = "sprinkler", "Sprinkler"
        RAINFED = "rainfed", "Rain-fed"
        RIVER = "river", "River / Pond"
        OTHER = "other", "Other"

    owner = models.ForeignKey("auth.User", on_delete=models.CASCADE, related_name="farms")
    name = models.CharField(max_length=120)
    location = models.CharField(max_length=200)
    village = models.CharField(max_length=120, blank=True)
    district = models.CharField(max_length=120, blank=True)
    state = models.CharField(max_length=120, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    area = models.DecimalField(max_digits=12, decimal_places=3, validators=[MinValueValidator(Decimal("0.001"))])
    area_unit = models.CharField(max_length=10, choices=AreaUnit.choices, default=AreaUnit.ACRE)
    soil_type = models.CharField(max_length=12, choices=SoilType.choices, default=SoilType.LOAMY)
    irrigation_method = models.CharField(
        max_length=12, choices=Irrigation.choices, default=Irrigation.RAINFED)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "name"], name="unique_farm_name_per_owner"),
        ]
        indexes = [models.Index(fields=["owner", "created_at"])]

    def __str__(self):
        return f"{self.name} ({self.owner.username})"
