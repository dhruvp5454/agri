"""Support & disputes - tickets a farmer or buyer raises, and the thread staff work them in.

`is_internal` on a message is the only privileged field here: it is a note for the people
inside the queue, and `support/services.py` sets it from the actor's grants so a requester
can never write one, whatever their request body claims.
"""
import uuid
from decimal import Decimal

from django.contrib.auth.models import User
from django.db import models

from core.models import TimeStampedModel


def generate_code():
    """A stable, human-readable ticket reference.

    Random rather than pk-based because the pk does not exist until the row is inserted,
    and two rows created in the same transaction must not collide on a placeholder.
    """
    while True:
        candidate = f"AS-{uuid.uuid4().hex[:8].upper()}"
        if not Ticket.objects.filter(code=candidate).exists():
            return candidate


class Ticket(TimeStampedModel):
    """One problem raised with AgriSathi, worked by the support queue."""

    class Category(models.TextChoices):
        GENERAL = "general", "General"
        ORDER = "order", "Order"
        BOOKING = "booking", "Booking"
        PAYMENT = "payment", "Payment"
        ACCOUNT = "account", "Account"
        TECHNICAL = "technical", "Technical"
        OTHER = "other", "Other"

    class Channel(models.TextChoices):
        WEB = "web", "Web"
        APP = "app", "App"
        PHONE = "phone", "Phone"
        WHATSAPP = "whatsapp", "WhatsApp"
        EMAIL = "email", "Email"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "Being worked"
        PENDING_USER = "pending_user", "Waiting on you"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    code = models.CharField(max_length=20, unique=True, default=generate_code)
    requester = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tickets")
    assignee = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="assigned_tickets")
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=12, choices=Category.choices,
                                default=Category.GENERAL)
    channel = models.CharField(max_length=12, choices=Channel.choices, default=Channel.WEB)
    priority = models.CharField(max_length=10, choices=Priority.choices,
                                default=Priority.NORMAL)
    status = models.CharField(max_length=13, choices=Status.choices, default=Status.OPEN)
    reference = models.CharField(max_length=120, blank=True,
                                 help_text="Order, booking or payment id the requester quotes. "
                                           "Free text - it is not checked against any table.")
    farm = models.ForeignKey("farms.Farm", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="support_tickets")
    first_response_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    resolution = models.TextField(blank=True)
    closing_note = models.TextField(blank=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["status", "priority", "-created_at"]),
            models.Index(fields=["requester", "status"]),
            models.Index(fields=["assignee", "status"]),
        ]

    def __str__(self):
        return f"{self.code} - {self.title}"

    @property
    def is_resolved_or_closed(self):
        """Nothing more can be said on a thread that has already been ended."""
        return self.status in (self.Status.RESOLVED, self.Status.CLOSED)

    @property
    def last_activity_at(self):
        """The most recent of creation, the last edit and the last message."""
        stamps = [self.created_at, self.updated_at]
        latest_message = (self.messages.order_by("-created_at")
                          .values_list("created_at", flat=True).first())
        if latest_message is not None:
            stamps.append(latest_message)
        return max(stamps)

    @property
    def resolution_hours(self):
        """How long this ticket took to resolve, or None while it has not been resolved."""
        if self.resolved_at is None:
            return None
        hours = (self.resolved_at - self.created_at).total_seconds() / 3600
        return Decimal(round(hours, 2))


class TicketMessage(TimeStampedModel):
    """One entry on a ticket's thread, from either side."""

    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="ticket_messages")
    body = models.TextField()
    is_internal = models.BooleanField(
        default=False,
        help_text="A note for the support queue only. Never serialized to the requester.",
    )

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["ticket", "created_at"])]

    def __str__(self):
        label = "internal note" if self.is_internal else "message"
        return f"{label} by {self.author.username} on ticket {self.ticket_id}"
