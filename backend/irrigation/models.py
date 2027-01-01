from django.contrib.auth.models import User
from django.contrib.auth.hashers import check_password, make_password
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel
import secrets


class IrrigationSchedule(TimeStampedModel):
    """A recurring irrigation plan for a farm (and optionally one plot/crop).

    `method` defaults to the farm's irrigation method but stays editable.
    `assumptions` records which inputs the recommendation was based on.
    """

    class Method(models.TextChoices):
        CANAL = "canal", "Canal"
        BOREWELL = "borewell", "Borewell / Tube well"
        DRIP = "drip", "Drip"
        SPRINKLER = "sprinkler", "Sprinkler"
        RAINFED = "rainfed", "Rain-fed"
        RIVER = "river", "River / Pond"
        OTHER = "other", "Other"

    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="irrigation_schedules")
    farm = models.ForeignKey("farms.Farm", on_delete=models.CASCADE, related_name="irrigation_schedules")
    crop = models.ForeignKey("crops.Crop", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="irrigation_schedules")
    method = models.CharField(max_length=12, choices=Method.choices)
    frequency_days = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(60)],
        help_text="Days between irrigation events (1-60).")
    amount_note = models.TextField(blank=True,
                                   help_text="How much water per event, in your own words.")
    assumptions = models.TextField(
        blank=True,
        help_text="Which inputs this plan used (soil type, method, crop stage, weather).")
    active = models.BooleanField(default=True)
    next_due_date = models.DateField()

    class Meta:
        ordering = ["next_due_date", "-created_at"]
        indexes = [models.Index(fields=["farmer", "active", "next_due_date"])]

    def __str__(self):
        return f"Irrigation {self.farm.name} every {self.frequency_days}d (next {self.next_due_date})"


class IrrigationEvent(TimeStampedModel):
    """One completed irrigation session against a schedule."""

    schedule = models.ForeignKey(IrrigationSchedule, on_delete=models.CASCADE, related_name="events")
    done_date = models.DateField(default=timezone.localdate)
    water_amount = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
        help_text="Optional; only fill when you actually meter the water.")
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-done_date", "-created_at"]
        indexes = [models.Index(fields=["schedule", "-done_date"])]

    def __str__(self):
        return f"Irrigation event on {self.done_date} (schedule {self.schedule_id})"


class Device(TimeStampedModel):
    """A soil-moisture/weather node the farmer registered for one farm.

    The device authenticates with a per-device key that is shown once at creation and
    stored only as a hash. `mode` is part of the record, not a UI label: a reading from
    a simulated device is stored as simulated so it can never be mistaken for hardware.
    """

    class Mode(models.TextChoices):
        REAL = "real", "Real hardware"
        SIMULATED = "simulated", "Simulated / test device"

    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="irrigation_devices")
    farm = models.ForeignKey("farms.Farm", on_delete=models.CASCADE,
                             related_name="irrigation_devices")
    name = models.CharField(max_length=100)
    device_id = models.CharField(
        max_length=40, unique=True,
        help_text="Identifier the hardware sends, e.g. AGR-001.")
    key_hash = models.CharField(max_length=128, editable=False)
    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.REAL)
    active = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["farmer", "active"])]

    def __str__(self):
        return f"{self.name} ({self.device_id})"

    @property
    def owner(self):
        """Alias so core.permissions.IsOwner understands the farmer field."""
        return self.farmer

    def set_key(self) -> str:
        """Generate a fresh device key and return the plaintext exactly once."""
        raw = f"agr_{secrets.token_urlsafe(24)}"
        self.key_hash = make_password(raw)
        self.save(update_fields=["key_hash", "updated_at"])
        return raw

    def check_key(self, raw: str) -> bool:
        return bool(raw) and check_password(raw, self.key_hash)


class SensorReading(TimeStampedModel):
    """One timestamped measurement posted by a registered device.

    The payload carries no pump command - AgriSathi only records the state the device
    reports. Controlling a pump needs hardware-specific integration that is not shipped.
    """

    class PumpStatus(models.TextChoices):
        ON = "on", "On"
        OFF = "off", "Off"
        UNKNOWN = "unknown", "Unknown / not reported"

    class Source(models.TextChoices):
        DEVICE = "device", "Real device"
        SIMULATED = "simulated", "Simulated device"

    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="readings")
    soil_moisture = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Volumetric soil moisture, percent.")
    temperature = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(-20), MaxValueValidator(60)],
        help_text="Air temperature at the node, Celsius.")
    humidity = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Relative humidity, percent.")
    pump_status = models.CharField(
        max_length=10, choices=PumpStatus.choices, default=PumpStatus.UNKNOWN)
    recorded_at = models.DateTimeField(
        default=timezone.now, db_index=True,
        help_text="When the device says it measured, not when the server received it.")
    source = models.CharField(max_length=10, choices=Source.choices,
                              default=Source.DEVICE)

    class Meta:
        ordering = ["-recorded_at", "-created_at"]
        indexes = [models.Index(fields=["device", "-recorded_at"])]

    def __str__(self):
        return f"{self.device.device_id} at {self.recorded_at:%Y-%m-%d %H:%M}"
