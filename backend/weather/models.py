from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel


class WeatherRecord(TimeStampedModel):
    """Cached weather observation/forecast snapshot for a farm (>=30 min cache)."""

    farm = models.ForeignKey("farms.Farm", on_delete=models.CASCADE, related_name="weather_records")
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    current = models.JSONField(default=dict, blank=True)
    daily = models.JSONField(default=list, blank=True)
    fetched_at = models.DateTimeField(default=timezone.now, db_index=True)
    alerts_evaluated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-fetched_at"]
        indexes = [models.Index(fields=["farm", "-fetched_at"])]

    def __str__(self):
        return f"Weather for {self.farm.name} @ {self.fetched_at:%Y-%m-%d %H:%M}"


class WeatherAlert(TimeStampedModel):
    """Model-generated alert derived from the latest cached forecast.

    NOT an official emergency warning - the `source` disclaimer is always
    included in the payload.
    """

    class AlertType(models.TextChoices):
        HEAVY_RAIN = "heavy_rain", "Heavy rain"
        HEAT = "heat", "Heat wave risk"
        FROST = "frost", "Frost risk"
        WIND = "wind", "Strong wind"

    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="weather_alerts")
    farm = models.ForeignKey(
        "farms.Farm", on_delete=models.CASCADE, null=True, blank=True, related_name="weather_alerts")
    alert_type = models.CharField(max_length=16, choices=AlertType.choices)
    severity = models.CharField(max_length=8, choices=Severity.choices, default=Severity.MEDIUM)
    message = models.TextField()
    source = models.CharField(
        max_length=100,
        default="forecast-model (not an official emergency warning)",
        editable=False,
    )
    is_read = models.BooleanField(default=False)
    date_bucket = models.DateField(default=timezone.localdate, help_text="Day used to deduplicate alerts.")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["farm", "alert_type", "date_bucket"],
                name="unique_weather_alert_per_farm_type_day",
            ),
        ]
        indexes = [models.Index(fields=["farmer", "is_read"])]

    def __str__(self):
        return f"{self.get_alert_type_display()} ({self.severity}) for farm {self.farm_id}"
