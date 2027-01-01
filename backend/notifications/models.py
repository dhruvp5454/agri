from django.db import models

from core.models import TimeStampedModel


class Notification(TimeStampedModel):
    """In-app notification. Extended by the notifications module build."""

    class Category(models.TextChoices):
        GENERAL = "general", "General"
        TASK = "task", "Task"
        ORDER = "order", "Order"
        BOOKING = "booking", "Booking"
        WEATHER = "weather", "Weather"
        PLANNER = "planner", "Planner"
        SYSTEM = "system", "System"

    user = models.ForeignKey("auth.User", on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=200)
    message = models.TextField(blank=True)
    category = models.CharField(max_length=12, choices=Category.choices,
                                default=Category.GENERAL)
    is_read = models.BooleanField(default=False, db_index=True)
    link = models.CharField(max_length=200, blank=True)
    # Additive optional field introduced by the notifications module build.
    # Records when a notification was marked read; cleared when set back to unread.
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read"])]

    def __str__(self):
        return f"{self.title} -> {self.user.username}"
