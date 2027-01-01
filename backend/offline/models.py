"""Offline farming mode - the server-side ledger behind a browser queue.

The queue itself lives in the farmer's browser (see `src/services/offline.js`): the notes,
tasks and records they type while there is no signal are held there as a list of real API
calls. This app is what makes that safe to replay:

* `SyncBatch`  - one registration of a device's queue, unique per user by `client_batch_id`,
  so a second device sees the same truth and a re-send cannot double-apply;
* `SyncMutation` - one queued call, unique per user by `client_mutation_id`, carrying the
  outcome of the replay so the batch status can be derived rather than asserted.

Nothing here pretends the whole app works offline. Payloads are stored as JSON for the
audit trail only - they are never serialized back out, listed in admin, or copied into a
notification.
"""
from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel


class SyncBatch(TimeStampedModel):
    """One offline queue as the server sees it. Status is derived from its mutations."""

    class Status(models.TextChoices):
        REGISTERED = "registered", "Registered"
        COMPLETED = "completed", "Completed"
        PARTIAL = "partial", "Partial"

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sync_batches")
    client_batch_id = models.CharField(
        max_length=64, help_text="Id minted in the browser. Unique per user, so a resend "
                                 "returns this same batch instead of double-applying.")
    device_label = models.CharField(max_length=120, blank=True)
    mutation_count = models.PositiveIntegerField(default=0)
    applied_count = models.PositiveIntegerField(default=0)
    failed_count = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REGISTERED)
    requested_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-requested_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "client_batch_id"],
                                    name="unique_client_batch_per_user"),
        ]
        indexes = [models.Index(fields=["user", "status"])]

    def __str__(self):
        return f"{self.device_label or 'batch'} - {self.status} ({self.mutation_count})"


class SyncMutation(TimeStampedModel):
    """One queued API call and the outcome of replaying it.

    `payload` is written once and never read back into any response, admin list or
    notification; the ledger keeps the shape so a batch can be audited, not the secrets.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sync_mutations")
    batch = models.ForeignKey(SyncBatch, on_delete=models.CASCADE, related_name="mutations")
    client_mutation_id = models.CharField(
        max_length=64, help_text="crypto.randomUUID() minted in the browser. Unique per user "
                                 "so the same queued item can never be applied twice.")
    method = models.CharField(max_length=7)
    path = models.CharField(max_length=300)
    resource = models.CharField(max_length=40, blank=True)
    payload = models.JSONField(default=dict, blank=True)
    result_status = models.PositiveIntegerField(null=True, blank=True)
    result_ref = models.CharField(max_length=120, blank=True,
                                  help_text="The server id the replay created, if any.")
    error = models.CharField(max_length=255, blank=True)
    applied_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "client_mutation_id"],
                                    name="unique_client_mutation_per_user"),
        ]
        indexes = [
            models.Index(fields=["batch", "result_status"]),
            models.Index(fields=["user", "result_status"]),
        ]

    def __str__(self):
        state = "pending" if self.result_status is None else str(self.result_status)
        return f"{self.method} {self.path} ({state})"

    @property
    def is_applied(self):
        return self.result_status is not None and 200 <= self.result_status < 300

    @property
    def is_failed(self):
        return self.result_status is not None and self.result_status >= 400

    @property
    def is_resolved(self):
        """The client told us how this replay went, good or bad."""
        return self.result_status is not None
