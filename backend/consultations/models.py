from datetime import date

from django.core.exceptions import ValidationError
from django.db import models

from core.models import TimeStampedModel

#: Honest framing returned with every consultation record.
STATUS_NOTE = "Requests are reviewed by the AgriSathi team; acceptance is not guaranteed."


def consultation_attachment_path(instance, filename):
    return f"consultations/{instance.farmer_id}/{filename}"


class ExpertProfile(TimeStampedModel):
    """Public-facing details for a verified expert, written by the expert themselves.

    Holding the EXPERT workspace is what grants access; this profile only advertises
    what the expert can help with, so an empty profile never looks like a promise.
    """

    user = models.OneToOneField(
        "auth.User", on_delete=models.CASCADE, related_name="expert_profile"
    )
    headline = models.CharField(
        max_length=120,
        blank=True,
        help_text="One line shown in the expert directory, e.g. 'Cotton agronomy, 12 years'.",
    )
    bio = models.TextField(
        blank=True, help_text="How you work with farmers, and what you specialise in."
    )
    expertise = models.CharField(
        max_length=300,
        blank=True,
        help_text="Comma-separated crops or topics, e.g. 'cotton, soil health, irrigation'.",
    )
    languages = models.CharField(
        max_length=120, blank=True, default="English",
        help_text="Languages you can hold a consultation in.",
    )
    years_experience = models.PositiveSmallIntegerField(default=0)
    is_accepting_requests = models.BooleanField(
        default=True,
        help_text="Turn off when you are at capacity; the queue stops showing new work.",
    )
    max_open_requests = models.PositiveSmallIntegerField(
        default=10,
        help_text="How many open requests you are willing to carry at once.",
    )

    class Meta:
        ordering = ["user__username"]

    def __str__(self):
        return f"Expert profile for {self.user.username}"

    @property
    def owner(self):
        return self.user

    @property
    def open_request_count(self):
        return self.user.expert_consultations.filter(
            status__in=ConsultationRequest.OPEN_STATUSES
        ).count()

    @property
    def has_capacity(self):
        return self.is_accepting_requests and self.open_request_count < self.max_open_requests

    @property
    def expertise_list(self):
        return [item.strip() for item in self.expertise.split(",") if item.strip()]


class ExpertAvailability(TimeStampedModel):
    """A weekly window an expert is willing to take consultations in."""

    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    expert = models.ForeignKey(
        "auth.User", on_delete=models.CASCADE, related_name="expert_availability"
    )
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["weekday", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["expert", "weekday", "start_time", "end_time"],
                name="unique_expert_availability_window",
            )
        ]

    def __str__(self):
        return (
            f"{self.get_weekday_display()} {self.start_time:%H:%M}-{self.end_time:%H:%M}"
        )

    @property
    def owner(self):
        return self.expert

    def clean(self):
        super().clean()
        if self.start_time and self.end_time and self.start_time >= self.end_time:
            raise ValidationError({"end_time": "The window must end after it starts."})


class ConsultationRequest(TimeStampedModel):
    """A farmer's request for a guided consultation, handled by the AgriSathi team.

    No external expert is promised: the team reviews the request and either schedules it,
    declines it, or leaves it cancelled, and the outcome is recorded here.
    """

    class Slot(models.TextChoices):
        MORNING = "morning", "Morning"
        AFTERNOON = "afternoon", "Afternoon"
        EVENING = "evening", "Evening"

    class ContactPreference(models.TextChoices):
        IN_APP = "in_app", "In-app message"
        PHONE = "phone", "Phone call"

    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        ASSIGNED = "assigned", "Assigned"
        SCHEDULED = "scheduled", "Scheduled"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        REJECTED = "rejected", "Rejected"

    OPEN_STATUSES = {Status.REQUESTED, Status.ASSIGNED, Status.SCHEDULED}
    CLOSED_STATUSES = {Status.COMPLETED, Status.CANCELLED, Status.REJECTED}

    farmer = models.ForeignKey(
        "auth.User", on_delete=models.CASCADE, related_name="consultation_requests"
    )
    topic = models.CharField(max_length=200)
    description = models.TextField()
    preferred_date = models.DateField()
    slot = models.CharField(max_length=10, choices=Slot.choices, default=Slot.MORNING)
    contact_preference = models.CharField(
        max_length=10,
        choices=ContactPreference.choices,
        default=ContactPreference.IN_APP,
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.REQUESTED, db_index=True
    )
    assigned_expert = models.CharField(
        max_length=120,
        blank=True,
        help_text="Internal label for the team member handling the review (not an external expert).",
    )
    assigned_to = models.ForeignKey(
        "auth.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="expert_consultations",
        help_text="The AgriSathi expert account that claimed this request.",
    )
    farmer_notes = models.TextField(blank=True)
    attachment = models.FileField(
        upload_to=consultation_attachment_path,
        max_length=255,
        blank=True,
        help_text="Optional photo or PDF of the affected crop, up to 10 MB.",
    )
    expert_feedback = models.TextField(
        blank=True, help_text="Written only after review; visible to the requesting farmer."
    )

    class Meta:
        ordering = ["-preferred_date", "-created_at"]
        indexes = [
            models.Index(fields=["farmer", "status"]),
            models.Index(fields=["assigned_to", "status"]),
        ]

    def __str__(self):
        return f"{self.topic} ({self.get_status_display()})"

    @property
    def owner(self):
        """Alias so core.permissions.IsOwner understands the farmer field."""
        return self.farmer

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES

    def clean(self):
        super().clean()
        if self.preferred_date and self.preferred_date < date.today():
            raise ValidationError({"preferred_date": "Choose today or a future date."})
