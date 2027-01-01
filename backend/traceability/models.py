"""Crop traceability - harvest lots, their journey, and a public verification code.

Four rules shape these models.

1. **A QR code proves nothing by itself.** It encodes one URL
   (`settings.TRACE_PUBLIC_BASE_URL + "/verify/" + public_code`) that opens the records the
   farmer typed into AgriSathi. Nothing here is signed, notarised or checked by a third party,
   and `traceability/services.py` never claims otherwise.
2. **Privacy is a field list, not a promise.** `ProduceBatch` stores two independent opt-ins,
   `share_location` and `share_contact`, both default `False`. The public serializer reads only
   coarse text through them - never an exact address, coordinate, phone, email or money figure.
   `public_code` is random so a lot cannot be enumerated.
3. **A scan is a count, nothing more.** `BatchScan` holds the batch, an optional signed-in
   `user` and a timestamp. No IP, no user agent, no geolocation, no fingerprint; the aggregate
   is the only thing the API ever surfaces.
4. **Every journey entry says who typed it, and whether anybody looked.** `BatchEvent` is
   stamped with `recorded_by` when it is written, and an AgriSathi administrator may record a
   check of it in `verified_by` / `verified_at` / `verification_note`. `traceability/services.py`
   turns that into the farmer-entered / entered-by-staff / checked provenance the passport
   shows. Nothing here certifies a lot: a check means "compared with the records AgriSathi
   holds", never "tested", "inspected" or "approved".
"""
import secrets
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import TimeStampedModel

#: Prefix so a code reads as an AgriSathi trace on a label.
CODE_PREFIX = "AGT-"
#: Length of the random part. 10 characters of a 32-symbol alphabet is ~10^15 combinations,
#: so a code is neither sequential nor guessable.
CODE_LENGTH = 10
#: Uppercase alphanumerics with the four easily-misread symbols removed (`I`, `O`, `0`, `1`),
#: because a person at a mandi counter may have to type the code off a label into the lookup
#: box. 32 symbols x 10 positions is ~10^15 combinations.
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def make_public_code():
    """`AGT-` plus 10 random uppercase characters, retried until the code is unused.

    `secrets` rather than `random`: these codes are the only thing standing between a stranger
    and a farmer's published lot, so a predictable generator is not acceptable. The loop keeps
    the unique index from ever being the thing that rejects a save.
    """
    while True:
        candidate = CODE_PREFIX + "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
        if not ProduceBatch.objects.filter(public_code=candidate).exists():
            return candidate


class ProduceBatch(TimeStampedModel):
    """One real harvest lot a farmer keeps a traceable record for."""

    class Grade(models.TextChoices):
        A = "a", "Grade A"
        B = "b", "Grade B"
        C = "c", "Grade C"
        UNGRADED = "ungraded", "Ungraded"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        WITHDRAWN = "withdrawn", "Withdrawn"

    #: Left-open upper bounds, in quintals, with the label a verifier sees instead of the
    #: exact weight. The band is derived from the stored quantity by `quantity_band`, so it is
    #: a different rendering of the farmer's own number rather than a second figure to keep in
    #: step. Deliberately coarse: a buyer must not learn the size of a lot from the public page.
    QUANTITY_BANDS = [
        (Decimal("1"), "Under 1 quintal"),
        (Decimal("10"), "1 to 10 quintals"),
        (Decimal("50"), "10 to 50 quintals"),
        (Decimal("100"), "50 to 100 quintals"),
        (None, "Over 100 quintals"),
    ]

    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="produce_batches")
    farm = models.ForeignKey("farms.Farm", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="produce_batches")
    crop_name = models.CharField(max_length=100)
    variety = models.CharField(max_length=100, blank=True)
    quantity_quintal = models.DecimalField(
        max_digits=12, decimal_places=3, validators=[MinValueValidator(Decimal("0.001"))])
    harvest_date = models.DateField()
    grade = models.CharField(max_length=9, choices=Grade.choices, default=Grade.UNGRADED)
    moisture_percent = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))])
    packaging = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.DRAFT)
    public_code = models.CharField(max_length=20, unique=True, default=make_public_code,
                                   editable=False,
                                   help_text="Minted by AgriSathi. Random, so one lot cannot be "
                                             "found by guessing the next number.")
    published_at = models.DateTimeField(null=True, blank=True)
    listing = models.ForeignKey("marketplace.ProduceListing", on_delete=models.SET_NULL,
                                null=True, blank=True, related_name="traceability_batches")
    #: Two separate opt-ins. Neither is on by default, and the public payload reads nothing
    #: geographical or contact-shaped unless the farmer switched the matching one up.
    share_location = models.BooleanField(
        default=False,
        help_text="Show a coarse village/district/state on the public page. Never an exact "
                  "address, and never the farm's coordinates.")
    share_contact = models.BooleanField(
        default=False,
        help_text="Invite a verifier to message the farmer through AgriSathi. Publishes no "
                  "phone number, email address or any other contact detail.")
    notes = models.TextField(blank=True,
                             help_text="The farmer's own note about this lot. Private: it is "
                                       "never part of the public payload.")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["farmer", "status", "-created_at"]),
            models.Index(fields=["status", "harvest_date"]),
        ]

    def __str__(self):
        return f"{self.public_code} - {self.crop_name} ({self.farmer.username})"

    @property
    def owner(self):
        """Alias so `core.permissions.IsOwner` reads this model too."""
        return self.farmer

    @property
    def is_published(self):
        return self.status == self.Status.PUBLISHED

    @property
    def quantity_band(self):
        """The lot's size as a band rather than a figure, for the public page."""
        for upper, label in self.QUANTITY_BANDS:
            if upper is None or self.quantity_quintal < upper:
                return label
        return self.QUANTITY_BANDS[-1][1]

    @property
    def coarse_location(self):
        """Village, district and state joined - and never `location`, never a coordinate.

        `farms.Farm.location` is free text a farmer may have written as a house or field
        address, and `latitude`/`longitude` are exact, so neither is ever readable from here.
        Blank parts drop out, and None is returned when there is no farm or no coarse label,
        which is what the public page shows when the farmer has not opted in.
        """
        farm = self.farm
        if farm is None:
            return None
        parts = [farm.village, farm.district, farm.state]
        label = ", ".join(part for part in parts if part)
        return label or None

    @property
    def scan_count(self):
        return self.scans.count()


class BatchEvent(TimeStampedModel):
    """One stage on a lot's journey, entered by the farmer who owns the lot."""

    class Stage(models.TextChoices):
        SOWN = "sown", "Sown"
        PLANTED = "planted", "Planted"
        HARVESTED = "harvested", "Harvested"
        GRADED = "graded", "Graded"
        STORED = "stored", "Stored"
        TRANSPORTED = "transported", "Transported"
        INSPECTED = "inspected", "Inspected"
        SOLD = "sold", "Sold"

    batch = models.ForeignKey(ProduceBatch, on_delete=models.CASCADE, related_name="events")
    stage = models.CharField(max_length=13, choices=Stage.choices)
    occurred_on = models.DateField()
    label = models.CharField(max_length=120, blank=True,
                             help_text="The farmer's own words for this step, e.g. 'Cut and "
                                       "cured in the shade'.")
    note = models.TextField(blank=True)
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="batch_events_recorded")
    #: The second half of the passport: *who typed this* is derived from `recorded_by`, and
    #: *whether anybody looked at it* is these three columns. `verified_at` is the fact of the
    #: check; `verified_by` may be null again if that account is deleted, which is why the
    #: public page reads the stamp, not the name.
    verified_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="batch_events_verified",
        help_text="The AgriSathi administrator who recorded a check of this entry. Null means "
                  "nobody has looked at it beyond the account that typed it in.")
    verified_at = models.DateTimeField(null=True, blank=True)
    verification_note = models.CharField(
        max_length=200, blank=True,
        help_text="What the check was, in the checker's own words, so a reader can judge it. "
                  "A check here means 'an administrator compared this entry with the records "
                  "AgriSathi holds' - not a lab test, not a certification.")

    class Meta:
        # Oldest first: this is a journey, and the public timeline reads it in that order.
        ordering = ["occurred_on", "id"]
        indexes = [models.Index(fields=["batch", "occurred_on", "id"])]

    @property
    def is_checked(self) -> bool:
        """Has an administrator recorded a check of this entry? The stamp is the evidence."""
        return self.verified_at is not None

    def __str__(self):
        checked = ", checked by AgriSathi" if self.is_checked else ""
        return f"{self.get_stage_display()} on {self.occurred_on} for {self.batch_id}{checked}"


class BatchScan(models.Model):
    """One look at a public lot.

    Deliberately not a `TimeStampedModel`, and deliberately only these three columns: a scan
    is a count of interest, so it carries no IP, no user agent, no referer and no device
    detail, and nothing here can be joined back to who was watching unless they were signed in
    and chose to let their own account be attached to their own view.
    """

    batch = models.ForeignKey(ProduceBatch, on_delete=models.CASCADE, related_name="scans")
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="batch_scans")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["batch", "-created_at"])]

    def __str__(self):
        who = self.user.username if self.user_id else "an anonymous visitor"
        return f"view of {self.batch_id} by {who}"
