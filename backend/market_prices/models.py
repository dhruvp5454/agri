from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel


class MarketPrice(TimeStampedModel):
    """Mandi (market yard) price observation for a crop on a given date.

    Data may come from a live agmarknet fetch (source="agmarknet") or from the
    bundled sample seed (source="sample-seed"); the API surfaces this honestly
    via `is_sample_data` so the UI never presents invented prices as live.
    """

    class Unit(models.TextChoices):
        QUINTAL = "quintal", "Quintal"
        KG = "kg", "Kilogram"
        TON = "ton", "Ton"

    SOURCE_SAMPLE_SEED = "sample-seed"
    SOURCE_AGMARKNET = "agmarknet"

    crop_name = models.CharField(max_length=100, db_index=True)
    market = models.CharField(max_length=120, help_text="Mandi / market yard name")
    state = models.CharField(max_length=100, db_index=True)
    district = models.CharField(max_length=100, blank=True)
    min_price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    max_price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    modal_price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    unit = models.CharField(max_length=10, choices=Unit.choices, default=Unit.QUINTAL)
    obs_date = models.DateField("observation date", db_index=True)
    source = models.CharField(max_length=50, default=SOURCE_SAMPLE_SEED)
    fetched_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-obs_date", "-modal_price"]
        constraints = [
            models.UniqueConstraint(
                fields=["crop_name", "market", "unit", "obs_date"],
                name="uniq_marketprice_crop_market_unit_date",
            )
        ]
        indexes = [
            models.Index(fields=["crop_name", "obs_date"]),
            models.Index(fields=["state", "obs_date"]),
            models.Index(fields=["obs_date"]),
        ]

    def __str__(self):
        return f"{self.crop_name} @ {self.market} ({self.obs_date}) ₹{self.modal_price}/{self.unit}"

    @property
    def is_sample_data(self):
        return self.source == self.SOURCE_SAMPLE_SEED
