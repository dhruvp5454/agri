from django.contrib.auth.models import User
from django.db import models

from core.models import TimeStampedModel


class FarmTask(TimeStampedModel):
    """A calendar task for the farmer. Overdue status is computed, never stored."""

    class TaskType(models.TextChoices):
        SOWING = "sowing", "Sowing"
        IRRIGATION = "irrigation", "Irrigation"
        FERTILIZING = "fertilizing", "Fertilizing"
        PEST_MONITORING = "pest_monitoring", "Pest monitoring"
        HARVESTING = "harvesting", "Harvesting"
        OTHER = "other", "Other"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"

    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tasks")
    farm = models.ForeignKey("farms.Farm", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="tasks")
    crop = models.ForeignKey("crops.Crop", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="tasks")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    task_type = models.CharField(max_length=20, choices=TaskType.choices, default=TaskType.OTHER)
    due_date = models.DateField()
    priority = models.CharField(max_length=8, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["due_date", "created_at"]
        indexes = [
            models.Index(fields=["farmer", "status", "due_date"]),
            models.Index(fields=["due_date"]),
        ]

    def __str__(self):
        return f"{self.title} due {self.due_date} ({self.status})"

    @property
    def is_overdue(self):
        from django.utils import timezone

        return self.status != self.Status.COMPLETED and self.due_date < timezone.localdate()
