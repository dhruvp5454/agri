"""Risk & yield planning - season plans, harvest records and evidence-backed risk flags.

Three honesty rules shape this app:

1. The yield assumption is the farmer's. ``SeasonPlan.assumed_yield_q_per_ha`` is a
   required input the farmer types; nothing here guesses a yield from thin air, and the
   platform never claims a model produced a number it did not produce.
2. Every projection snapshot that is persisted carries ``basis``, ``confidence``,
   ``assumptions``, ``reason`` and ``computed_at``, so a page can always say exactly how
   the number was made and when. The low/high band comes from the farmer's own
   comparable ``HarvestEntry`` history when there are at least two comparable harvest
   records; otherwise it is a fixed +/-20% band around the farmer's assumption, clearly
   labelled ``assumed-inputs`` with ``confidence: "low"`` and a stated reason.
3. ``RiskFlag`` rows are derived only from real evidence - unread weather alerts, overdue
   tasks, irrigation schedules past due with no completion, high-severity field
   observations and harvested crops with no recorded harvest entry. No evidence, no flag.
"""
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel


class SeasonPlan(TimeStampedModel):
    """One farmer's plan for one crop on one farm, plus its persisted projection."""

    #: Same values as ``crops.Crop.Season`` - reused deliberately so plans and crops
    #: speak the same vocabulary (per the wave-3 contract, without touching crops).
    class Season(models.TextChoices):
        KHARIF = "kharif", "Kharif"
        RABI = "rabi", "Rabi"
        ZAYED = "zayed", "Zayed (Summer)"
        PERENNIAL = "perennial", "Perennial"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        CLOSED = "closed", "Closed"

    class Basis(models.TextChoices):
        ASSUMED_INPUTS = "assumed-inputs", "Assumed inputs only"
        HARVEST_HISTORY = "harvest-history", "My harvest history"

    class Confidence(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="season_plans")
    farm = models.ForeignKey("farms.Farm", on_delete=models.CASCADE, related_name="season_plans")
    crop_name = models.CharField(max_length=100)
    variety = models.CharField(max_length=100, blank=True)
    season = models.CharField(max_length=12, choices=Season.choices, default=Season.KHARIF)
    area_hectares = models.DecimalField(
        max_digits=12, decimal_places=3, validators=[MinValueValidator(Decimal("0.001"))])
    sown_date = models.DateField(null=True, blank=True)
    expected_harvest_date = models.DateField(null=True, blank=True)
    assumed_yield_q_per_ha = models.DecimalField(
        max_digits=9, decimal_places=3, validators=[MinValueValidator(Decimal("0.001"))],
        help_text="The farmer's own yield assumption in quintals per hectare. "
                  "Required input - AgriSathi never fills this in for you.",
    )
    budget_cost = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))])
    expected_price_per_quintal = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))])
    status = models.CharField(max_length=6, choices=Status.choices, default=Status.DRAFT)
    notes = models.TextField(blank=True)

    # ---- persisted projection snapshot (written only by planning.services) ----
    projected_total_q = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    projected_low_q = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    projected_high_q = models.DecimalField(max_digits=14, decimal_places=3, null=True, blank=True)
    projected_cost = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    projected_revenue = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    projected_margin = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    basis = models.CharField(max_length=16, choices=Basis.choices, blank=True)
    confidence = models.CharField(max_length=6, choices=Confidence.choices, blank=True)
    assumptions = models.JSONField(
        default=list, blank=True,
        help_text="Plain-language list of every assumption the projection rests on.")
    projection_notes = models.JSONField(
        default=dict, blank=True,
        help_text="Why a projection figure is null (e.g. no ledger date window, no price).")
    projection_reason = models.TextField(
        blank=True,
        help_text="Why the band is an assumed-inputs band (e.g. no comparable history yet).")
    history_count = models.PositiveIntegerField(
        default=0, help_text="Comparable harvest records the band was derived from.")
    computed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["farmer", "status"]),
            models.Index(fields=["farm", "season"]),
        ]

    def __str__(self):
        return f"{self.crop_name} ({self.get_season_display()}) @ {self.farm.name} - " \
               f"{self.get_status_display()}"

    @property
    def expected_total_q(self):
        """Live arithmetic on the farmer's own inputs: area x assumed yield. Never stored."""
        return (self.area_hectares or Decimal("0")) * (self.assumed_yield_q_per_ha or Decimal("0"))

    @property
    def is_editable(self):
        """A closed plan is the farmer's history; services refuse writes on its fields."""
        return self.status != self.Status.CLOSED


class HarvestEntry(models.Model):
    """One recorded harvest against a plan - genuinely new data, entered by the farmer.

    Deliberately a plain model (no updated_at churn from other apps): a harvest record is
    append-only in spirit; edits rewrite what was actually gathered and sold.
    """

    plan = models.ForeignKey(SeasonPlan, on_delete=models.CASCADE, related_name="harvest_entries")
    recorded_on = models.DateField(default=timezone.localdate)
    quantity_quintal = models.DecimalField(
        max_digits=12, decimal_places=3, validators=[MinValueValidator(Decimal("0.001"))])
    moisture_percent = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))])
    sold_price_per_quintal = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))])
    buyer_name = models.CharField(max_length=200, blank=True)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-recorded_on", "-created_at"]
        indexes = [models.Index(fields=["plan", "-recorded_on"])]

    def __str__(self):
        return f"{self.quantity_quintal}q of {self.plan.crop_name} on {self.recorded_on}"

    @property
    def farmer(self):
        """Ownership of an entry is ownership of its plan (used by core.permissions.IsOwner)."""
        return self.plan.farmer


class RiskFlag(models.Model):
    """A risk the planner raised from a real row in another app - never invented.

    ``source`` names the evidence class (``weather-alert``, ``open-task``,
    ``irrigation-gap``, ``field-observation``, ``harvest-gap``) and refresh dedupes on
    ``(source, title, plan, farm)``, so re-running it cannot manufacture duplicates.
    """

    class Category(models.TextChoices):
        WEATHER = "weather", "Weather"
        IRRIGATION = "irrigation", "Irrigation"
        PEST = "pest", "Pest / disease"
        WATER = "water", "Water"
        PRICE = "price", "Price"
        OPERATION = "operation", "Operation"

    class Severity(models.TextChoices):
        INFO = "info", "Info"
        WATCH = "watch", "Watch"
        HIGH = "high", "High"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        ACKNOWLEDGED = "acknowledged", "Acknowledged"
        RESOLVED = "resolved", "Resolved"

    plan = models.ForeignKey(SeasonPlan, on_delete=models.CASCADE, null=True, blank=True,
                             related_name="risk_flags")
    farm = models.ForeignKey("farms.Farm", on_delete=models.CASCADE, null=True, blank=True,
                             related_name="planning_risk_flags")
    category = models.CharField(max_length=12, choices=Category.choices)
    severity = models.CharField(max_length=8, choices=Severity.choices, default=Severity.INFO)
    title = models.CharField(max_length=200)
    detail = models.TextField(blank=True)
    source = models.CharField(max_length=24)
    detected_on = models.DateField(default=timezone.localdate)
    status = models.CharField(max_length=13, choices=Status.choices, default=Status.OPEN)
    resolved_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-detected_on", "-created_at"]
        indexes = [
            models.Index(fields=["plan", "status"]),
            models.Index(fields=["farm", "status"]),
            models.Index(fields=["source", "status"]),
        ]

    def __str__(self):
        return f"[{self.get_severity_display()}] {self.title} ({self.source})"

    @property
    def farmer(self):
        """Ownership: a plan flag belongs to the plan's farmer; a farm flag to the owner."""
        if self.plan_id is not None:
            return self.plan.farmer
        return self.farm.owner if self.farm_id is not None else None

    @property
    def is_open(self):
        return self.status != self.Status.RESOLVED
