"""Append-only trail of the actions a person should be able to account for later."""
from __future__ import annotations

from django.conf import settings
from django.contrib.auth.models import User
from django.db import models

from core.models import TimeStampedModel


class AuditEvent(TimeStampedModel):
    """One privileged or sensitive action, recorded at the moment it happened.

    Rows are written by `audit.services.record()` and are never edited afterwards, which is
    why the admin surface is read-only. Names are stored as they were *then* so the trail
    still makes sense after an account is renamed or deleted.
    """

    class Action(models.TextChoices):
        LOGIN = "login", "Sign-in"
        LOGIN_FAILED = "login_failed", "Failed sign-in"
        LOGOUT = "logout", "Sign-out"
        REGISTER = "register", "Account created"
        WORKSPACE_SWITCH = "workspace_switch", "Workspace switched"
        WORKSPACE_DENIED = "workspace_denied", "Workspace refused"
        ROLE_GRANTED = "role_granted", "Workspace granted"
        ROLE_REVOKED = "role_revoked", "Workspace revoked"
        VERIFICATION_APPROVED = "verification_approved", "Credential approved"
        VERIFICATION_REJECTED = "verification_rejected", "Credential rejected"
        ADMIN_TIER_ASSIGNED = "admin_tier_assigned", "Administrator remit changed"
        ACCOUNT_SUSPENDED = "account_suspended", "Account suspended"
        ACCOUNT_REINSTATED = "account_reinstated", "Account reinstated"
        ACCOUNT_DEACTIVATED = "account_deactivated", "Account deactivated"
        ACCOUNT_DELETION_REQUESTED = "account_deletion_requested", "Account deletion requested"
        ACCOUNT_DELETION_WITHDRAWN = "account_deletion_withdrawn", "Account deletion withdrawn"
        ACCOUNT_DELETION_REJECTED = "account_deletion_rejected", "Account deletion declined"
        ACCOUNT_CLOSED = "account_closed", "Account closed and anonymised"
        PASSWORD_CHANGED = "password_changed", "Password changed"
        PASSWORD_RESET = "password_reset", "Password reset by email link"
        LISTING_REMOVED = "listing_removed", "Listing removed"
        LISTING_RESTORED = "listing_restored", "Listing restored"
        ORDER_CANCELLED = "order_cancelled", "Order cancelled"
        BOOKING_CANCELLED = "booking_cancelled", "Booking cancelled"
        REPORT_EXPORTED = "report_exported", "Report exported"
        ANNOUNCEMENT_SENT = "announcement_sent", "Announcement sent"
        POST_HIDDEN = "post_hidden", "Post hidden"
        POST_REPORT_RESOLVED = "post_report_resolved", "Post report resolved"

    class Via(models.TextChoices):
        API = "api", "API"
        ADMIN = "admin", "Django admin"
        SYSTEM = "system", "System"

    actor = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_events"
    )
    actor_label = models.CharField(max_length=150, blank=True)
    target = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_targets"
    )
    target_label = models.CharField(max_length=150, blank=True)
    action = models.CharField(max_length=32, choices=Action.choices, db_index=True)
    workspace = models.CharField(max_length=20, blank=True)
    via = models.CharField(max_length=10, choices=Via.choices, default=Via.API)
    detail = models.JSONField(default=dict, blank=True)
    origin_hash = models.CharField(
        max_length=16,
        blank=True,
        help_text="Truncated salted hash of the request origin. The address itself is never stored.",
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["action", "created_at"]),
            models.Index(fields=["actor", "created_at"]),
            models.Index(fields=["target", "created_at"]),
        ]
        verbose_name = "audit event"
        verbose_name_plural = "audit events"

    def __str__(self):
        who = self.actor_label or "anonymous"
        return f"{self.created_at:%Y-%m-%d %H:%M} {who} · {self.get_action_display()}"

    @staticmethod
    def hash_origin(ip: str) -> str:
        """A stable, non-reversible cluster key for an origin address."""
        import hashlib

        if not ip:
            return ""
        salt = str(getattr(settings, "SECRET_KEY", ""))[:16]
        return hashlib.sha256(f"{salt}|{ip}".encode()).hexdigest()[:16]
