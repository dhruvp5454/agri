from django.apps import apps
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models
from decimal import Decimal

from core.models import TimeStampedModel


class ProduceListing(TimeStampedModel):
    """A farmer's produce up for sale on the marketplace.

    Public-read; only the seller can edit. Contact details (email/phone) are
    deliberately never exposed via the API - buyers must go through orders.
    """

    class Unit(models.TextChoices):
        KG = "kg", "Kilogram"
        QUINTAL = "quintal", "Quintal"
        TON = "ton", "Ton"

    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        PARTIALLY_SOLD = "partially_sold", "Partially Sold"
        SOLD_OUT = "sold_out", "Sold Out"
        REMOVED = "removed", "Removed"

    # Confirmed demand: orders in these statuses reserve stock.
    RESERVED_ORDER_STATUSES = ["pending", "accepted", "completed"]

    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name="listings")
    farm = models.ForeignKey("farms.Farm", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="listings")
    crop_name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    variety = models.CharField(max_length=100, blank=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=2,
                                   validators=[MinValueValidator(Decimal("0.01"))])
    unit = models.CharField(max_length=10, choices=Unit.choices, default=Unit.QUINTAL)
    price_per_unit = models.DecimalField(max_digits=12, decimal_places=2,
                                         validators=[MinValueValidator(Decimal("0.01"))])
    harvest_date = models.DateField(null=True, blank=True)
    location = models.CharField(max_length=200)
    state = models.CharField(max_length=100)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE)
    photos = models.FileField(upload_to="listings/", null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["crop_name", "status"]),
            models.Index(fields=["state", "status"]),
        ]

    def __str__(self):
        return f"{self.crop_name} ({self.quantity}{self.unit}) by {self.seller.username}"

    @property
    def farmer(self):
        """Alias so core.permissions.IsOwner works with the `seller` field."""
        return self.seller

    @property
    def reserved_quantity(self):
        order_model = apps.get_model("orders", "Order")
        from django.db.models import Sum
        total = order_model.objects.filter(
            listing=self, status__in=self.RESERVED_ORDER_STATUSES
        ).aggregate(total=Sum("quantity"))["total"]
        return total or 0

    @property
    def available_quantity(self):
        remaining = self.quantity - self.reserved_quantity
        return remaining if remaining > 0 else Decimal("0")


class ListingInquiry(TimeStampedModel):
    """A buyer's question about one listing, answered by its seller.

    Contact details stay out of it: the thread runs inside AgriSathi, so a seller's
    email or phone is never exposed in a listing payload.
    """

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        ANSWERED = "answered", "Answered"
        CLOSED = "closed", "Closed"

    listing = models.ForeignKey(ProduceListing, on_delete=models.CASCADE,
                                related_name="inquiries")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE,
                              related_name="listing_inquiries")
    seller = models.ForeignKey(User, on_delete=models.CASCADE,
                               related_name="inquiries_received")
    message = models.TextField()
    reply = models.TextField(blank=True)
    replied_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices,
                              default=Status.OPEN, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["seller", "status"]),
            models.Index(fields=["buyer", "status"]),
        ]

    def __str__(self):
        return f"Inquiry #{self.pk} on {self.listing.crop_name}"


class ListingReview(TimeStampedModel):
    """One review per completed order, written by its buyer.

    Eligibility is enforced by the API, not the UI: an order must exist, be completed,
    and belong to the reviewer. The rating is about the transaction, not the crop's
    agronomic quality.
    """

    order = models.OneToOneField("orders.Order", on_delete=models.CASCADE,
                                 related_name="review")
    listing = models.ForeignKey(ProduceListing, on_delete=models.CASCADE,
                                related_name="reviews")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_written")
    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_received")
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)],
        help_text="1 to 5 stars.")
    comment = models.TextField(blank=True)
    seller_reply = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["listing", "-created_at"]),
                   models.Index(fields=["seller", "-created_at"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5),
                                   name="marketplace_review_rating_1_5")
        ]

    def __str__(self):
        return f"{self.rating}/5 on order #{self.order_id}"
