"""AI farm copilot - models owned by the copilot app.

The copilot assembles a prioritised daily brief live, on every read, from this farmer's
own records. Only one thing is ever stored: a snapshot the farmer explicitly saves. A
saved `CopilotBrief` is that snapshot - the sections the rules produced, the per-source
counts and the headline - so the farmer can look back at what the copilot saw on a given
day. It is written only when the user asks for it (``POST /api/v1/copilot/briefs/``);
``GET .../brief/`` never touches the database for writes.

Nothing in here invents content: `sections` and `source_counts` are serialized copies of
what `copilot/services.py` computed from real querysets, and `mode` records honestly
whether an AI narrative was attached or the brief is purely rule-built.
"""
from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel


class CopilotBrief(TimeStampedModel):
    """A saved snapshot of one daily brief, owned by the farmer who saved it."""

    class Mode(models.TextChoices):
        RULES = "rules", "Rule-built"
        AI = "ai", "AI narrative"

    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="copilot_briefs")
    farm = models.ForeignKey("farms.Farm", on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="copilot_briefs")
    generated_at = models.DateTimeField(default=timezone.now, db_index=True,
                                        help_text="The day/time this snapshot was taken.")
    mode = models.CharField(max_length=8, choices=Mode.choices, default=Mode.RULES)
    model_label = models.CharField(max_length=120, blank=True,
                                   help_text="Provider model that wrote the narrative, if any.")
    headline = models.CharField(max_length=240, blank=True)
    sections = models.JSONField(default=list, blank=True,
                                help_text="Priority sections the rules produced, as computed.")
    source_counts = models.JSONField(default=dict, blank=True,
                                     help_text="Row count per allowed source, as computed.")

    class Meta:
        ordering = ["-generated_at", "-id"]
        verbose_name = "copilot brief"
        verbose_name_plural = "copilot briefs"
        indexes = [models.Index(fields=["farmer", "-generated_at"])]

    def __str__(self):
        scope = self.farm.name if self.farm else "all farms"
        return f"Copilot brief {self.pk} for {self.farmer.username} ({scope}) {self.generated_at:%Y-%m-%d}"
