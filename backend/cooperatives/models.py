"""FPO & cooperative societies, their members and their bulk trade.

A society is created and run by one account holding the FPO / Cooperative Manager
workspace (`accounts.models.Role.COOPERATIVE`). Farmers ask to join it and the society's
manager decides; the manager then raises bulk input asks and bulk produce offers on the
society's behalf. Everything here is a record of what the society itself claims - the
registration number is free text and AgriSathi neither checks it nor brokers the money.
"""
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

from core.models import TimeStampedModel


class Cooperative(TimeStampedModel):
    """One farmer producer organisation / cooperative society.

    `registration_no` is whatever the manager types in; nothing in AgriSathi verifies it
    against a registrar, so the serializer and the admin say so instead of implying a
    check that never happened.
    """

    name = models.CharField(max_length=150, unique=True)
    registration_no = models.CharField(
        max_length=60, blank=True,
        help_text="Society registration number as the manager states it. "
                  "AgriSathi does not verify it against any registrar.",
    )
    district = models.CharField(max_length=120)
    state = models.CharField(max_length=100)
    manager = models.ForeignKey(
        "auth.User", on_delete=models.CASCADE, related_name="managed_cooperatives",
        help_text="The account that runs this society in AgriSathi.",
    )
    contact_phone = models.CharField(max_length=15, blank=True)
    about = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["state", "district"])]

    def __str__(self):
        return f"{self.name} ({self.district}, {self.state})"


class CooperativeMember(TimeStampedModel):
    """One farmer's membership of one society, and the manager's decision on it.

    `status` starts as `pending` when the farmer asks; only the society's manager (or an
    AgriSathi administrator) moves it, and `joined_on` is written by the service at the
    moment of approval rather than typed in by the farmer.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Awaiting the manager"
        APPROVED = "approved", "Approved member"
        REJECTED = "rejected", "Rejected"
        LEFT = "left", "No longer a member"

    cooperative = models.ForeignKey(Cooperative, on_delete=models.CASCADE,
                                     related_name="memberships")
    farmer = models.ForeignKey("auth.User", on_delete=models.CASCADE,
                               related_name="cooperative_memberships")
    joined_on = models.DateField(null=True, blank=True,
                                 help_text="Set by AgriSathi when the manager approves the "
                                           "request; blank for anything not approved.")
    status = models.CharField(max_length=10, choices=Status.choices,
                              default=Status.PENDING)
    note = models.CharField(max_length=200, blank=True,
                            help_text="Why the farmer wants to join, plus any note the "
                                      "manager adds while deciding.")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["cooperative", "farmer"],
                                    name="one_membership_per_farmer_per_society")
        ]
        indexes = [models.Index(fields=["cooperative", "status"])]

    def __str__(self):
        return f"{self.farmer.username} in {self.cooperative.name} ({self.get_status_display()})"


class BulkPurchaseRequest(TimeStampedModel):
    """A society's aggregated ask for farm inputs, raised by its manager.

    AgriSathi records the ask; suppliers are contacted and paid off-platform, so there is
    no price or invoiced amount on this row.
    """

    class InputType(models.TextChoices):
        SEED = "seed", "Seed"
        FERTILIZER = "fertilizer", "Fertilizer"
        PESTICIDE = "pesticide", "Pesticide / crop protection"
        FUEL = "fuel", "Fuel"
        DRIP = "drip", "Drip / micro-irrigation"
        OTHER = "other", "Other input"

    class Status(models.TextChoices):
        OPEN = "open", "Open for quotes"
        QUOTED = "quoted", "Supplier quotes received"
        CLOSED = "closed", "Closed"
        CANCELLED = "cancelled", "Cancelled"

    cooperative = models.ForeignKey(Cooperative, on_delete=models.CASCADE,
                                    related_name="bulk_purchases")
    created_by = models.ForeignKey("auth.User", on_delete=models.CASCADE,
                                   related_name="bulk_purchases_created")
    title = models.CharField(max_length=150)
    input_type = models.CharField(max_length=12, choices=InputType.choices)
    quantity = models.DecimalField(max_digits=9, decimal_places=2,
                                    validators=[MinValueValidator(Decimal("0.01"))])
    unit = models.CharField(max_length=20,
                            help_text="Unit the society works in, e.g. bag, kg, litre, set.")
    needed_by = models.DateField(null=True, blank=True)
    budget = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                 help_text="The society's own ceiling for this ask, if it "
                                           "has set one. No payment runs through AgriSathi.")
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.OPEN)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["cooperative", "status"])]

    def __str__(self):
        return (f"{self.title} - {self.quantity} {self.unit} {self.get_input_type_display()} "
                f"for {self.cooperative.name} ({self.get_status_display()})")


class BulkSaleListing(TimeStampedModel):
    """Bulk produce the society offers, in its own words.

    `crop_name` is free text on purpose: a society may offer a graded or mixed commodity
    that is not a `crops.Crop` row, and pointing at a table it does not use would be a
    invented link rather than data.
    """

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        RESERVED = "reserved", "Reserved with a buyer"
        SOLD = "sold", "Sold"
        CLOSED = "closed", "Closed without a buyer"

    cooperative = models.ForeignKey(Cooperative, on_delete=models.CASCADE,
                                    related_name="bulk_sales")
    created_by = models.ForeignKey("auth.User", on_delete=models.CASCADE,
                                   related_name="bulk_sales_created")
    crop_name = models.CharField(max_length=100,
                                 help_text="Commodity as the society names it.")
    quantity_tonnes = models.DecimalField(max_digits=9, decimal_places=2,
                                          validators=[MinValueValidator(Decimal("0.01"))])
    price_per_quintal = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Price the society asks per quintal. AgriSathi stores tonnes, so it does "
                  "not publish a total value for an offer - that would need a conversion "
                  "the society never agreed to.",
    )
    available_from = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.OPEN)
    location = models.CharField(max_length=200, blank=True,
                                 help_text="Pickup point as the manager writes it.")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["cooperative", "status"])]

    def __str__(self):
        return (f"{self.quantity_tonnes} t {self.crop_name} at Rs {self.price_per_quintal}/q "
                f"- {self.cooperative.name} ({self.get_status_display()})")
