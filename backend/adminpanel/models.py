"""Administrative workflow records that the append-only audit trail is not meant to carry.

Only decisions with a written reason and a date live here. Platform-wide counters and
charts are never stored: they are computed from the apps that own the data, so the admin
dashboard cannot drift away from the records underneath it.
"""
from __future__ import annotations

from django.conf import settings
from django.db import models

from core.models import TimeStampedModel


class VerificationDecision(TimeStampedModel):
    """One credential decision on a workspace grant, with the reason given.

    Rows are written by the approval centre and read back to show history; nothing edits
    them afterwards. `grant` is kept when a grant is deleted so the decision outlives the
    row it was about, with the role and username snapshotted as they were then.
    """

    class Decision(models.TextChoices):
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        RECHECK_REQUIRED = "recheck_required", "Recheck required"

    grant = models.ForeignKey(
        "accounts.UserRole",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="decisions",
    )
    role_snapshot = models.CharField(max_length=20, blank=True)
    username_snapshot = models.CharField(max_length=150, blank=True)
    decision = models.CharField(max_length=20, choices=Decision.choices, db_index=True)
    reason = models.TextField(blank=True)
    expires_on = models.DateField(null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verifications_decided",
    )
    decided_by_label = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["decision", "created_at"]),
            models.Index(fields=["role_snapshot", "created_at"]),
        ]
        verbose_name = "verification decision"
        verbose_name_plural = "verification decisions"

    def __str__(self):
        who = self.username_snapshot or "account"
        return f"{self.get_decision_display()} · {who} · {self.role_snapshot}"
