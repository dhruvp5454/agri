from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from core.models import TimeStampedModel


class Role(models.TextChoices):
    """Platform workspaces. A user may hold several, each independently granted."""

    FARMER = "farmer", "Farmer"
    BUYER = "buyer", "Buyer"
    EQUIPMENT = "equipment", "Equipment Provider"
    TRANSPORTER = "transporter", "Transporter"
    WAREHOUSE = "warehouse", "Warehouse Operator"
    EXPERT = "expert", "Agricultural Expert"
    COOPERATIVE = "cooperative", "FPO / Cooperative Manager"
    FIELD_OFFICER = "field_officer", "Field Officer"
    SUPPORT = "support", "Support Staff"
    ADMIN = "admin", "Administrator"


#: Roles a person may pick for themselves on the registration form. These are the
#: service businesses that can onboard without a document check first.
SELF_SERVICE_ROLES = [Role.FARMER, Role.BUYER, Role.EQUIPMENT, Role.TRANSPORTER, Role.WAREHOUSE]

#: Privileged or institutional roles that only an existing administrator can grant.
CONTROLLED_ROLES = [Role.EXPERT, Role.COOPERATIVE, Role.FIELD_OFFICER, Role.SUPPORT, Role.ADMIN]

#: Landing workspace when an account has no usable grant (e.g. everything revoked).
DEFAULT_ROLE = Role.FARMER


class FarmerProfile(TimeStampedModel):
    """One profile per user; created automatically on registration."""

    class Language(models.TextChoices):
        EN = "en", "English"
        HI = "hi", "Hindi"
        GU = "gu", "Gujarati"
        MR = "mr", "Marathi"

    class Theme(models.TextChoices):
        SYSTEM = "system", "Match my device"
        LIGHT = "light", "Light"
        DARK = "dark", "Dark"

    class AccountState(models.TextChoices):
        """How an administrator has left this account. Enforced, not decorative.

        SUSPENDED and DEACTIVATED both clear `User.is_active`, so Django's own
        authentication backend refuses a new sign-in; the label records why.
        DELETION_REQUESTED is set by the account owner and stays signable only until
        an administrator decisions the request in the control room.
        """

        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"
        DEACTIVATED = "deactivated", "Deactivated"
        DELETION_REQUESTED = "deletion_requested", "Deletion requested"
        CLOSED = "closed", "Closed at owner's request"

    REQUIRED_FOR_COMPLETE = [
        "full_name", "phone", "location", "state", "preferred_language",
        "farming_experience_years",
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    full_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=15, blank=True)
    location = models.CharField(max_length=200, blank=True)
    state = models.CharField(max_length=100, blank=True)
    preferred_language = models.CharField(
        max_length=2, choices=Language.choices, default=Language.EN
    )
    theme_preference = models.CharField(
        max_length=6,
        choices=Theme.choices,
        default=Theme.SYSTEM,
        help_text="Light, dark, or follow the device. Saved per account so it follows "
        "the person to another browser.",
    )
    farming_experience_years = models.PositiveIntegerField(default=0)
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True)
    active_role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=DEFAULT_ROLE,
        help_text="Workspace opened after login. Must be a role the user actually holds.",
    )
    account_state = models.CharField(
        max_length=20,
        choices=AccountState.choices,
        default=AccountState.ACTIVE,
        db_index=True,
    )
    account_state_reason = models.CharField(max_length=300, blank=True)
    account_state_changed_at = models.DateTimeField(null=True, blank=True)

    @property
    def completion_percent(self):
        filled = sum(
            1 for f in self.REQUIRED_FOR_COMPLETE
            if getattr(self, f, None) not in (None, "", 0)
        )
        return round(filled * 100 / len(self.REQUIRED_FOR_COMPLETE))

    def __str__(self):
        return f"Profile of {self.user.username}"


class UserRole(TimeStampedModel):
    """One grant of a workspace to a user. Multiple rows per user = multi-role account.

    `is_approved` exists because an Expert must be verified before their answers reach
    farmers; an unverified grant keeps the account out of the expert queue entirely.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="role_grants")
    role = models.CharField(max_length=20, choices=Role.choices)
    is_approved = models.BooleanField(default=True)
    granted_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="roles_granted"
    )
    note = models.CharField(max_length=200, blank=True)
    verified_at = models.DateTimeField(
        null=True, blank=True,
        help_text="When an administrator last checked this grant; null means never reviewed.",
    )
    expires_at = models.DateField(
        null=True, blank=True,
        help_text="Credential expiry. A past date puts the grant back in the recheck queue.",
    )

    class Meta:
        ordering = ["role"]
        constraints = [
            models.UniqueConstraint(fields=["user", "role"], name="unique_role_per_user")
        ]

    @property
    def expired(self) -> bool:
        """True when a recorded expiry date has passed."""
        return self.expires_at is not None and self.expires_at < timezone.localdate()

    def __str__(self):
        if not self.is_approved:
            state = "pending verification"
        elif self.expired:
            state = "verification expired"
        else:
            state = "approved"
        return f"{self.user.username} - {self.get_role_display()} ({state})"


@receiver(post_save, sender=User)
def ensure_farmer_profile(sender, instance, created, **kwargs):
    if not FarmerProfile.objects.filter(user=instance).exists():
        FarmerProfile.objects.create(user=instance)
    if not UserRole.objects.filter(user=instance, role=DEFAULT_ROLE).exists():
        UserRole.objects.create(user=instance, role=DEFAULT_ROLE)


class AccountDeletionRequest(TimeStampedModel):
    """An account owner's request to close the account, reviewed by an administrator.

    The request itself does not erase anything. On approval the account is anonymised
    and deactivated instead of deleted, because orders, claims and audit rows must stay
    attributable; `accounts.services.close_account()` is the only writer of that state.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Awaiting review"
        APPROVED = "approved", "Closed and anonymised"
        REJECTED = "rejected", "Declined"
        WITHDRAWN = "withdrawn", "Withdrawn by the owner"

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="deletion_request"
    )
    reason = models.CharField(max_length=500, blank=True)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="deletion_requests_reviewed",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Deletion request for {self.user_id} ({self.status})"
