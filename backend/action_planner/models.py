"""AI Farm Action Planner - the persistent half of AgriSathi's signature module.

`copilot` answers "what does my farm look like today" and deliberately stores nothing.
This app answers "so what should I do about it", and a plan a farmer can act on has to be
a row: it needs a decision (accept / dismiss / schedule), the calendar task an accepted
action turns into, and the outcome the farmer records afterwards.

Honesty contract, enforced by the field set itself:

* Every action names the rule that produced it (`method` + `rule_key`) and the tables it
  read (`source_tables`), so a card can always show how it was derived.
* `confidence` is a documented band, never an invented percentage, and
  `confidence_reason` states why the band is what it is.
* `cost_min` / `cost_max` are only ever filled from the farmer's *own* ledger rows. With
  no such rows they stay ``None`` and `cost_unavailable_reason` says so.
* `data_as_of` plus `is_stale` carry the age of the underlying record, so a two-year-old
  soil test can never be presented as current.
* Nothing here claims the planner learned anything. Recorded outcomes change what the
  *rules* say about that action next time (see `services._outcome_context`) and feed the
  outcome report; the classifier and the crop model are untouched by them.
"""
from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel


class FarmAction(TimeStampedModel):
    """One prioritised recommendation, its decision, the task it became, its outcome."""

    class Priority(models.TextChoices):
        HIGH = "high", "High"
        MEDIUM = "medium", "Medium"
        LOW = "low", "Low"

    class Status(models.TextChoices):
        PENDING = "pending", "Suggested"
        SCHEDULED = "scheduled", "Scheduled"
        ACCEPTED = "accepted", "Accepted"
        DISMISSED = "dismissed", "Dismissed"
        EXPIRED = "expired", "No longer applicable"

    class Confidence(models.TextChoices):
        HIGH = "high", "High"
        MEDIUM = "medium", "Medium"
        LOW = "low", "Low"

    class Method(models.TextChoices):
        RULES = "rules", "Documented rule"
        MODEL = "model", "Validated model output"

    class Outcome(models.TextChoices):
        IMPROVED = "improved", "Situation improved"
        NO_CHANGE = "no_change", "No visible change"
        WORSE = "worse", "Got worse"
        NOT_APPLICABLE = "not_applicable", "Was not applicable"

    # --- ownership ------------------------------------------------------------
    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="farm_actions")
    farm = models.ForeignKey("farms.Farm", on_delete=models.CASCADE, related_name="farm_actions")
    crop = models.ForeignKey("crops.Crop", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="farm_actions")

    # --- identity of the suggestion ------------------------------------------
    rule_key = models.CharField(max_length=64, help_text="Stable id of the rule that produced this.")
    rule_version = models.CharField(max_length=16, blank=True)
    title = models.CharField(max_length=200)
    reason = models.TextField(blank=True, help_text="Why this is being suggested, in one or two lines.")
    detail = models.TextField(blank=True, help_text="What to actually do.")
    supporting_data = models.JSONField(
        default=dict, blank=True,
        help_text="The exact values this was derived from, as read from the database.")
    source_tables = models.JSONField(default=list, blank=True)
    link = models.CharField(max_length=120, blank=True, help_text="Frontend route with the underlying records.")

    priority = models.CharField(max_length=6, choices=Priority.choices, default=Priority.MEDIUM)
    #: Mirrors `priority` as an integer so a paginated list can be ordered by importance in
    #: the database. Kept in sync by `save()`; the UI never supplies it.
    priority_rank = models.PositiveSmallIntegerField(default=1, editable=False)
    suggested_date = models.DateField(null=True, blank=True)
    timing_note = models.TextField(blank=True)
    task_type = models.CharField(max_length=20, blank=True,
                                 help_text="FarmTask task_type an accepted action becomes.")

    # --- cost, honestly gated ------------------------------------------------
    currency = models.CharField(max_length=3, default="INR")
    cost_min = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    cost_max = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    cost_basis = models.CharField(max_length=120, blank=True,
                                  help_text="Which of the farmer's own records the band came from.")
    cost_unavailable_reason = models.TextField(blank=True)

    # --- provenance ----------------------------------------------------------
    method = models.CharField(max_length=8, choices=Method.choices, default=Method.RULES)
    method_label = models.CharField(max_length=120, blank=True)
    confidence = models.CharField(max_length=6, choices=Confidence.choices, default=Confidence.MEDIUM)
    confidence_reason = models.TextField(blank=True)
    data_as_of = models.DateTimeField(null=True, blank=True,
                                      help_text="Age of the underlying record, not of this row.")
    is_stale = models.BooleanField(default=False)
    staleness_note = models.CharField(max_length=200, blank=True)
    warning = models.TextField(blank=True)

    # --- decision ------------------------------------------------------------
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.TextField(blank=True, help_text="Dismiss reason, or a note added on accept.")
    scheduled_for = models.DateField(null=True, blank=True)

    # --- what happened after -------------------------------------------------
    task = models.OneToOneField("calendar_tasks.FarmTask", on_delete=models.SET_NULL,
                                null=True, blank=True, related_name="source_action")
    outcome = models.CharField(max_length=14, choices=Outcome.choices, null=True, blank=True)
    outcome_note = models.TextField(blank=True)
    outcome_recorded_at = models.DateTimeField(null=True, blank=True)
    outcome_context = models.TextField(
        blank=True,
        help_text="What the farmer's own recorded history says about this action, at generation time.")

    generated_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-priority_rank", "suggested_date", "-generated_at"]
        verbose_name = "farm action"
        verbose_name_plural = "farm actions"
        indexes = [
            models.Index(fields=["farmer", "status", "-generated_at"]),
            models.Index(fields=["farm", "rule_key"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.status}) for {self.farm.name}"

    def save(self, *args, **kwargs):
        self.priority_rank = {self.Priority.HIGH: 0, self.Priority.MEDIUM: 1,
                              self.Priority.LOW: 2}.get(self.priority, 1)
        super().save(*args, **kwargs)

    @property
    def has_cost_band(self):
        return self.cost_min is not None and self.cost_max is not None
