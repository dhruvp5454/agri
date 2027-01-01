"""Field operations: the visits an officer makes, what they saw, and what is still owed.

Three rows, one workflow. A `FieldVisit` books an officer at a farmer's farm, a
`CropObservation` records what the officer found there, and a `FollowUpTask` is the thing
somebody still has to do about it.

`visit_problems()`, `observation_problems()` and `follow_up_problems()` are the only place
these row-level rules are written down. The model's `clean()` uses them so a Django admin
form cannot save nonsense, and `field_operations/services.py` uses them so the API cannot
either - one rule, two doors, no drift.
"""
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from accounts.models import Role
from accounts.services import has_role
from core.models import TimeStampedModel


def approved_farmer(user):
    """True when this account actually holds the Farmer workspace it is being booked for."""
    return bool(getattr(user, "pk", None)) and has_role(user, Role.FARMER)


def visit_problems(*, officer, farmer, farm=None, scheduled_date=None, is_new=False):
    """{field: message} for every rule this visit breaks; {} when it is sound.

    `scheduled_date` is only checked against the clock when the row is being created - a
    visit that simply sat in `scheduled` past its own date is still a real row, and it is
    completed or cancelled, not silently rewritten.
    """
    problems = {}
    if getattr(farmer, "pk", None) is None:
        return {"farmer": "A field visit is always booked for one farmer."}
    if officer is not None and officer.pk == farmer.pk:
        problems["farmer"] = ("An officer cannot book a visit to themselves - the farmer "
                              "and the officer must be two different accounts.")
    if not approved_farmer(farmer):
        problems["farmer"] = (
            f"{farmer.username} does not hold an approved {Role.FARMER.label} workspace, "
            f"so there is no farmer to visit."
        )
    if farm is not None and farm.owner_id != farmer.pk:
        problems["farm"] = (f"{farm.name} belongs to {farm.owner.username}, not to "
                            f"{farmer.username}. Choose one of that farmer's own farms.")
    if is_new and scheduled_date is not None and scheduled_date < timezone.localdate():
        problems["scheduled_date"] = "Choose today or a future date for the visit."
    return problems


def observation_problems(*, visit, farm):
    """{field: message} for an observation that does not line up with the visit it claims."""
    if visit is None or farm is None or visit.farm_id is None:
        return {}
    if visit.farm_id != farm.pk:
        return {"visit": (f"Visit #{visit.pk} is booked on {visit.farm.name}, so an "
                          f"observation cannot be recorded against {farm.name}.")}
    return {}


def follow_up_problems(*, farmer, farm=None, observation=None):
    """{field: message} for a follow-up pointed at the wrong farmer, farm or observation."""
    problems = {}
    if getattr(farmer, "pk", None) is None:
        return {"farmer": "A follow-up is always owed to one farmer."}
    if not approved_farmer(farmer):
        problems["farmer"] = (
            f"{farmer.username} does not hold an approved {Role.FARMER.label} workspace, "
            f"so no task can be owed to them."
        )
    if farm is not None and farm.owner_id != farmer.pk:
        problems["farm"] = (f"{farm.name} belongs to {farm.owner.username}, not to "
                            f"{farmer.username}.")
    if observation is not None:
        if farm is not None and observation.farm_id != farm.pk:
            problems["observation"] = (f"Observation #{observation.pk} was recorded on "
                                       f"{observation.farm.name}, not on the farm named here.")
        elif farm is None and observation.farm.owner_id != farmer.pk:
            problems["observation"] = (f"Observation #{observation.pk} was recorded on "
                                       f"{observation.farm.name}, which belongs to "
                                       f"{observation.farm.owner.username}, not to "
                                       f"{farmer.username}.")
    return problems


class FieldVisit(TimeStampedModel):
    """One officer's visit to one farmer, optionally pinned to one of that farmer's farms.

    `village` is stored rather than derived so a visit is still addressable after the farm
    row is gone (`farm` is nullable by design), and `outcome` is the officer's own words at
    completion - a cancellation reason lands there too, because nothing else on this row
    records who called it off and why.
    """

    class Slot(models.TextChoices):
        MORNING = "morning", "Morning"
        AFTERNOON = "afternoon", "Afternoon"
        EVENING = "evening", "Evening"

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    officer = models.ForeignKey(User, on_delete=models.CASCADE,
                                related_name="field_visits_as_officer")
    farmer = models.ForeignKey(User, on_delete=models.CASCADE,
                               related_name="field_visits_as_farmer")
    farm = models.ForeignKey("farms.Farm", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="field_visits")
    village = models.CharField(max_length=200)
    purpose = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    scheduled_date = models.DateField()
    slot = models.CharField(max_length=9, choices=Slot.choices, default=Slot.MORNING)
    status = models.CharField(max_length=12, choices=Status.choices,
                              default=Status.SCHEDULED)
    completed_at = models.DateTimeField(null=True, blank=True)
    outcome = models.TextField(
        blank=True,
        help_text="What the visit achieved, written by the officer on completion. A "
                  "cancelled visit keeps the caller's reason here instead.",
    )

    class Meta:
        ordering = ["scheduled_date", "slot"]
        indexes = [models.Index(fields=["officer", "status", "scheduled_date"]),
                   models.Index(fields=["farmer", "status"])]

    def __str__(self):
        return (f"Visit #{self.pk}: {self.officer.username} to {self.farmer.username} "
                f"at {self.village} on {self.scheduled_date} ({self.get_status_display()})")

    def clean(self):
        super().clean()
        problems = visit_problems(officer=self.officer, farmer=self.farmer, farm=self.farm,
                                  scheduled_date=self.scheduled_date,
                                  is_new=self.pk is None)
        if problems:
            raise ValidationError(problems)


class CropObservation(TimeStampedModel):
    """What an officer recorded on the ground - a pest, a nutrient symptom, a water problem.

    `crop` and `severity` are the officer's own reading of the field; `visit` is nullable
    because a farm may outlive the visit row it came from, and an officer can also record
    an observation for a farm they were never booked on.
    """

    class ObservationType(models.TextChoices):
        PEST = "pest", "Pest"
        DISEASE = "disease", "Disease"
        NUTRIENT = "nutrient", "Nutrient"
        WATER = "water", "Water"
        GROWTH = "growth", "Growth"
        OTHER = "other", "Other"

    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    visit = models.ForeignKey(FieldVisit, on_delete=models.SET_NULL, null=True, blank=True,
                              related_name="observations")
    farm = models.ForeignKey("farms.Farm", on_delete=models.CASCADE,
                             related_name="crop_observations")
    recorded_by = models.ForeignKey(User, on_delete=models.CASCADE,
                                    related_name="crop_observations")
    crop = models.CharField(max_length=100)
    observation_type = models.CharField(max_length=8, choices=ObservationType.choices)
    severity = models.CharField(max_length=6, choices=Severity.choices)
    notes = models.TextField(blank=True)
    observed_on = models.DateField()
    follow_up_required = models.BooleanField(default=False)

    class Meta:
        ordering = ["-observed_on", "-created_at"]
        indexes = [models.Index(fields=["farm", "severity"]),
                   models.Index(fields=["observed_on"])]

    def __str__(self):
        return (f"{self.get_observation_type_display()} on {self.crop} at "
                f"{self.farm.name} ({self.get_severity_display()}) on {self.observed_on}")

    def clean(self):
        super().clean()
        problems = observation_problems(visit=self.visit, farm=self.farm)
        if problems:
            raise ValidationError(problems)


class FollowUpTask(TimeStampedModel):
    """A task an officer owes a farmer: spray this, bring a soil sample, meet again.

    `due_date` is required - a follow-up with no date is a note, not a task - and
    `is_overdue` is computed from the clock rather than stored, so a row nobody touched
    cannot claim to be current.
    """

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In progress"
        DONE = "done", "Done"
        CANCELLED = "cancelled", "Cancelled"

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    farmer = models.ForeignKey(User, on_delete=models.CASCADE,
                               related_name="farmer_follow_ups")
    farm = models.ForeignKey("farms.Farm", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="follow_ups")
    observation = models.ForeignKey(CropObservation, on_delete=models.SET_NULL, null=True,
                                    blank=True, related_name="follow_ups")
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                                    related_name="assigned_follow_ups",
                                    help_text="Who has to do this. Defaults to the officer "
                                              "who raised the task.")
    due_date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancellation_note = models.TextField(blank=True)

    class Meta:
        ordering = ["due_date", "-created_at"]
        indexes = [models.Index(fields=["assigned_to", "status", "due_date"]),
                   models.Index(fields=["farmer", "status"])]

    @property
    def is_overdue(self):
        """Unfinished and past its date - a finished task was never late for long."""
        return (self.status not in (self.Status.DONE, self.Status.CANCELLED)
                and self.due_date < timezone.localdate())

    def __str__(self):
        return (f"Follow-up #{self.pk}: {self.title} for {self.farmer.username} "
                f"due {self.due_date} ({self.get_status_display()})")

    def clean(self):
        super().clean()
        problems = follow_up_problems(farmer=self.farmer, farm=self.farm,
                                      observation=self.observation)
        if problems:
            raise ValidationError(problems)
