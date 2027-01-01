"""Crop insurance tracking - the policy a farmer holds and the claims filed against it.

Rule the whole app obeys: AgriSathi is a tracker, not an insurer. Nothing here decides a
payout, approves a claim or speaks for an insurer. A policy row records what the farmer was
told they hold; a claim records what the farmer reported and what the insurer's own
correspondence (free text, `insurer_reference` / `decision_notes`) later said. The platform
never writes a number the farmer or an AgriSathi administrator did not type.

`renewal_due` on a policy is derived, not trusted from storage: the `status` column keeps a
`renewal_due` value the farmer may set, but the boolean the pages read is recomputed from
`end_date` so a stale status never lies about an expiring cover.
"""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel

#: A policy is worth flagging for renewal this close to its end date.
RENEWAL_WINDOW_DAYS = 45


def renewal_window_end():
    return timezone.localdate() + timedelta(days=RENEWAL_WINDOW_DAYS)


class InsurancePolicy(TimeStampedModel):
    """One crop insurance cover a farmer holds with an insurer."""

    class CoverType(models.TextChoices):
        AREA_BASED = "area_based", "Area-based"
        WEATHER_INDEX = "weather_index", "Weather-index"
        ASSET = "asset", "Asset"

    class AreaUnit(models.TextChoices):
        ACRE = "acre", "Acre"
        HECTARE = "hectare", "Hectare"
        GUNTHA = "guntha", "Guntha"
        BIGHA = "bigha", "Bigha"
        GROUND = "ground", "Ground"
        CENT = "cent", "Cent"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        RENEWAL_DUE = "renewal_due", "Renewal due"
        LAPSED = "lapsed", "Lapsed"
        CLOSED = "closed", "Closed"

    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name="insurance_policies")
    scheme_name = models.CharField(max_length=120)
    insurer_name = models.CharField(max_length=120)
    policy_number = models.CharField(max_length=60)
    farm = models.ForeignKey("farms.Farm", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="insurance_policies")
    crop_name = models.CharField(max_length=100)
    cover_type = models.CharField(max_length=14, choices=CoverType.choices,
                                  default=CoverType.AREA_BASED)
    insured_area = models.DecimalField(
        max_digits=12, decimal_places=3, validators=[MinValueValidator(Decimal("0"))])
    area_unit = models.CharField(max_length=10, choices=AreaUnit.choices,
                                 default=AreaUnit.ACRE)
    sum_insured = models.DecimalField(
        max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    premium = models.DecimalField(
        max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-end_date", "-created_at"]
        indexes = [
            models.Index(fields=["farmer", "status"]),
            models.Index(fields=["end_date", "status"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["farmer", "policy_number"],
                                    name="unique_policy_number_per_farmer"),
        ]

    def __str__(self):
        return f"{self.policy_number} - {self.crop_name} ({self.farmer.username})"

    @property
    def renewal_due(self):
        """Derived truth: cover ending within the window, or already past, and not closed.

        A closed policy is finished, so it is never flagged for renewal whatever its dates.
        """
        if self.status == self.Status.CLOSED:
            return False
        return self.end_date <= renewal_window_end()

    @property
    def days_to_end(self):
        """Whole days until cover ends; negative once it has passed."""
        return (self.end_date - timezone.localdate()).days


class InsuranceClaim(TimeStampedModel):
    """A loss a farmer reports against one of their own policies."""

    class LossType(models.TextChoices):
        DROUGHT = "drought", "Drought"
        FLOOD = "flood", "Flood"
        HAIL = "hail", "Hail"
        PEST = "pest", "Pest"
        DISEASE = "disease", "Disease"
        FIRE = "fire", "Fire"
        STORM = "storm", "Storm"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        UNDER_REVIEW = "under_review", "Under review"
        SETTLED = "settled", "Settled"
        DECLINED = "declined", "Declined"
        WITHDRAWN = "withdrawn", "Withdrawn"
        CLOSED = "closed", "Closed"

    policy = models.ForeignKey(InsurancePolicy, on_delete=models.CASCADE, related_name="claims")
    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                               related_name="insurance_claims")
    loss_type = models.CharField(max_length=10, choices=LossType.choices,
                                 default=LossType.OTHER)
    event_date = models.DateField()
    estimated_loss = models.DecimalField(
        max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    affected_area = models.DecimalField(
        max_digits=12, decimal_places=3, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Area hit, in the policy's own area unit. Optional.")
    description = models.TextField()
    insurer_reference = models.CharField(
        max_length=120, blank=True,
        help_text="Whatever the insurer called this claim, in the farmer's words. Free text; "
                  "it is never checked against any insurer system.")
    next_action = models.CharField(
        max_length=200, blank=True,
        help_text="What the farmer still has to do, in their words.")
    next_action_due = models.DateField(
        null=True, blank=True,
        help_text="A deadline the farmer sets. AgriSathi cannot know the insurer's deadline.")
    status = models.CharField(max_length=13, choices=Status.choices, default=Status.DRAFT)
    settlement_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
        help_text="The amount recorded as settled, typed by an administrator from the "
                  "insurer's letter. AgriSathi does not compute or approve it.")
    decision_notes = models.TextField(
        blank=True,
        help_text="What the insurer's own correspondence said, in the recorder's words.")
    submitted_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["farmer", "status"]),
            models.Index(fields=["policy", "status"]),
        ]

    def __str__(self):
        return f"Claim #{self.pk} ({self.get_loss_type_display()}) on {self.policy_id}"

    @property
    def is_open(self):
        """Still on foot: filed and awaiting a decision. A draft is not yet filed."""
        return self.status in (self.Status.SUBMITTED, self.Status.UNDER_REVIEW)

    @property
    def days_to_decision(self):
        """Whole days between filing and the recorded decision, or None while undecided."""
        if self.submitted_at is None or self.decided_at is None:
            return None
        return max(int((self.decided_at - self.submitted_at).total_seconds() // 86400), 0)


def claim_document_path(instance, filename):
    """Evidence files stay under a dated private folder; they are never a public URL."""
    stamp = timezone.now().strftime("%Y%m")
    safe = (filename or "document").replace("\\", "/").rsplit("/", 1)[-1]
    return f"insurance/claims/{stamp}/{safe}"


class ClaimDocument(TimeStampedModel):
    """A photo, scan or PDF a farmer attaches to a claim as evidence."""

    claim = models.ForeignKey(InsuranceClaim, on_delete=models.CASCADE, related_name="documents")
    file = models.FileField(upload_to=claim_document_path, max_length=255)
    label = models.CharField(max_length=120, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                    null=True, related_name="uploaded_claim_documents")

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["claim", "created_at"])]

    def __str__(self):
        name = self.label or (self.file.name.rsplit("/", 1)[-1] if self.file else "document")
        return f"{name} on claim #{self.claim_id}"

    @property
    def uploaded_at(self):
        """Upload time is the row's own creation stamp; no separate column to drift."""
        return self.created_at


class ClaimEvent(models.Model):
    """The audit trail of a claim: who moved it, from what to what, and the note they gave.

    Every transition in `insurance/services.py` writes one of these, so a claim's history is
    reconstructable and no status change can happen silently.
    """

    claim = models.ForeignKey(InsuranceClaim, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                              blank=True, related_name="claim_events")
    note = models.TextField(blank=True)
    from_status = models.CharField(max_length=13, blank=True)
    to_status = models.CharField(max_length=13)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["claim", "created_at"])]

    def __str__(self):
        label = self.actor.username if self.actor else "system"
        return f"{label}: {self.from_status or 'new'} -> {self.to_status} on claim #{self.claim_id}"
