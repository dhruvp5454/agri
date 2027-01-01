from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models

from core.models import TimeStampedModel

PAYMENT_NOTE = "Order record only - no payment is processed by AgriSathi."


class DeliveryAddress(TimeStampedModel):
    """A buyer's saved delivery address. One of them may be the default."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="delivery_addresses")
    label = models.CharField(max_length=60, blank=True, help_text="e.g. Home, Farm office")
    recipient_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=15)
    line1 = models.CharField(max_length=200)
    line2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pincode = models.CharField(max_length=10, blank=True)
    is_default = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_default", "-created_at"]
        indexes = [models.Index(fields=["user", "is_default"])]

    def __str__(self):
        return f"{self.label or self.recipient_name} - {self.city}"

    @property
    def owner(self):
        return self.user

    @property
    def full_address(self) -> str:
        parts = [self.line1, self.line2, self.city, self.state, self.pincode]
        return ", ".join(part for part in parts if part)


class Order(TimeStampedModel):
    """A purchase request against a marketplace listing.

    AgriSathi records the deal only; no money moves through this system
    (see `payment_note` on the API).
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    listing = models.ForeignKey("marketplace.ProduceListing", on_delete=models.CASCADE,
                                related_name="orders")
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="purchase_orders")
    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sale_orders")
    quantity = models.DecimalField(max_digits=12, decimal_places=2,
                                   validators=[MinValueValidator(Decimal("0.01"))])
    agreed_unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    buyer_message = models.TextField(blank=True)
    delivery_address = models.ForeignKey(
        DeliveryAddress, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="orders")
    # Snapshot: the saved address can be edited or deleted later; the order keeps what
    # the buyer chose at the time.
    delivery_name = models.CharField(max_length=120, blank=True)
    delivery_phone = models.CharField(max_length=15, blank=True)
    delivery_address_text = models.CharField(max_length=600, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["buyer", "status"]),
            models.Index(fields=["seller", "status"]),
        ]

    def __str__(self):
        return f"Order #{self.pk} {self.quantity} x {self.listing.crop_name} -> {self.seller.username}"


class OrderStatusEvent(TimeStampedModel):
    """Append-only audit trail of every order status transition."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="status_events")
    from_status = models.CharField(max_length=12, blank=True)
    to_status = models.CharField(max_length=12)
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name="order_events_caused")

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Order #{self.order_id}: {self.from_status or 'new'} -> {self.to_status}"
