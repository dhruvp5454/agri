"""Role grants and workspace selection - the single source of truth for who may open which dashboard.

Every permission class and serializer reads these helpers, so a role is enforced in
Django rather than inferred from which buttons React happens to render.
"""
from __future__ import annotations

from django.contrib.auth.models import User
from django.db.models import Q
from django.utils import timezone

from accounts.models import DEFAULT_ROLE, CONTROLLED_ROLES, FarmerProfile, Role, UserRole


class RoleNotHeld(ValueError):
    """Raised when a user asks for a workspace they do not hold an approved grant for."""


def grants_for(user) -> list[UserRole]:
    if not getattr(user, "pk", None):
        return []
    return list(UserRole.objects.filter(user=user).select_related("user"))


def held_roles(user) -> list[str]:
    """Every role the user was granted, approved or not."""
    return [grant.role for grant in grants_for(user)]


def approved_roles(user) -> list[str]:
    """Roles the user may actually use. Unverified experts and expired grants are excluded."""
    return [grant.role for grant in grants_for(user) if grant.is_approved and not grant.expired]


def has_role(user, role: str) -> bool:
    """An approved, unexpired grant. A credential past its expiry date stops working."""
    if not getattr(user, "pk", None):
        return False
    return UserRole.objects.filter(user=user, role=role, is_approved=True).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gte=timezone.localdate())
    ).exists()


def is_platform_admin(user) -> bool:
    """Administrator for API purposes: ADMIN grant, Django staff flag, or superuser.

    `is_staff` counts because only an existing administrator can set it, accounts made
    before AgriSathi shipped roles already use it, and grant_role() keeps it in step with
    the ADMIN workspace either way.
    """
    return bool(getattr(user, "pk", None)) and (
        user.is_superuser or user.is_staff or has_role(user, Role.ADMIN)
    )


def grant_role(user, role: str, granted_by=None, is_approved: bool = True, note: str = ""):
    """Idempotently grant a workspace, keeping Django staff flags consistent with ADMIN.

    Django's own admin site still gates on `is_staff`, so an AgriSathi administrator
    must hold it too; otherwise the admin dashboard would link to a login it cannot use.
    """
    grant, _ = UserRole.objects.update_or_create(
        user=user,
        role=role,
        defaults={"is_approved": is_approved, "granted_by": granted_by, "note": note},
    )
    if role == Role.ADMIN:
        if user.is_staff != is_approved:
            user.is_staff = is_approved
            user.save(update_fields=["is_staff"])
    from audit.models import AuditEvent
    from audit.services import record

    record(
        AuditEvent.Action.ROLE_GRANTED,
        actor=granted_by,
        target=user,
        via=AuditEvent.Via.SYSTEM,
        detail={"role": role, "approved": is_approved, "note": note},
    )
    return grant


def revoke_role(user, role: str, revoked_by=None):
    deleted, _ = UserRole.objects.filter(user=user, role=role).delete()
    if role == Role.ADMIN and user.is_staff and not has_role(user, Role.ADMIN):
        user.is_staff = False
        user.save(update_fields=["is_staff"])
    from audit.models import AuditEvent
    from audit.services import record

    record(
        AuditEvent.Action.ROLE_REVOKED,
        actor=revoked_by,
        target=user,
        via=AuditEvent.Via.SYSTEM,
        detail={"role": role, "removed": deleted},
    )
    return deleted


def set_grant_approval(grant, approved: bool, *, by=None, note: str = "", expires_at=None):
    """Record an administrator's verification decision on an existing grant.

    Separate from `grant_role()` because a decision about proof is not the same event
    as handing out a workspace: the audit trail needs to tell the two apart, and a
    rejection must leave the grant in place so its history is not lost.
    """
    grant.is_approved = approved
    if note:
        grant.note = note[:200]
    grant.verified_at = timezone.localtime()
    if expires_at is not None:
        grant.expires_at = expires_at
    grant.save(update_fields=["is_approved", "note", "verified_at", "expires_at", "updated_at"])

    if grant.role == Role.ADMIN:
        # Django's own admin site gates on is_staff, so it has to follow the decision.
        if grant.user.is_staff != approved:
            grant.user.is_staff = approved
            grant.user.save(update_fields=["is_staff"])
    return grant


def workspace_for(user) -> str:
    """The dashboard this account opens: the saved choice if still valid, else a held one."""
    profile = FarmerProfile.objects.filter(user=user).first()
    usable = approved_roles(user)
    if profile and profile.active_role in usable:
        return profile.active_role
    if DEFAULT_ROLE in usable:
        return DEFAULT_ROLE
    return usable[0] if usable else DEFAULT_ROLE


def switch_workspace(user, role: str) -> str:
    """Persist the active workspace after checking the grant server-side.

    The role must be a value the caller genuinely holds - accepting any string here
    would let a farmer open the admin dashboard by editing the request body.
    """
    if role not in Role.values:
        raise RoleNotHeld(f"'{role}' is not a workspace AgriSathi offers.")
    if role not in approved_roles(user):
        raise RoleNotHeld(
            f"You do not have access to the {Role(role).label} workspace."
            if role not in CONTROLLED_ROLES
            else f"The {Role(role).label} workspace is assigned by an administrator."
        )
    profile, _ = FarmerProfile.objects.get_or_create(user=user)
    profile.active_role = role
    profile.save(update_fields=["active_role", "updated_at"])
    return role


def revoke_all_tokens(user) -> int:
    """Blacklist every refresh token issued to this account.

    Used when a credential changes or an account is closed: an access token already
    in a browser keeps working until it expires, but it cannot be renewed, so the
    session ends within the access-token lifetime.
    """
    from rest_framework_simplejwt.token_blacklist.models import (
        BlacklistedToken,
        OutstandingToken,
    )

    count = 0
    for token in OutstandingToken.objects.filter(user=user):
        _, created = BlacklistedToken.objects.get_or_create(token=token)
        count += int(created)
    return count


def close_account(user, *, actor=None, note: str = "", request=None):
    """Anonymise and deactivate an account after an approved deletion request.

    Rows that reference the account (orders, bookings, claims, audit events) are kept
    and stay attributable to the anonymised id; erasing them would rewrite financial
    history. Personal profile fields and the avatar are cleared instead.
    """
    from django.db import transaction

    from accounts.models import AccountDeletionRequest

    with transaction.atomic():
        profile, _ = FarmerProfile.objects.get_or_create(user=user)
        previous_state = profile.account_state

        user.username = f"deleted_user_{user.pk}"
        user.email = ""
        user.first_name = ""
        user.last_name = ""
        user.set_unusable_password()
        user.is_active = False
        user.is_staff = False
        user.save(update_fields=["username", "email", "first_name", "last_name",
                                 "password", "is_active", "is_staff"])

        if profile.avatar:
            profile.avatar.delete(save=False)
        profile.full_name = ""
        profile.phone = ""
        profile.location = ""
        profile.state = ""
        profile.farming_experience_years = 0
        profile.avatar = None
        profile.account_state = FarmerProfile.AccountState.CLOSED
        profile.account_state_reason = (note or "Closed at the account holder's request.")[:300]
        profile.account_state_changed_at = timezone.localtime()
        profile.save()

        UserRole.objects.filter(user=user).delete()
        revoke_all_tokens(user)

        try:
            from marketplace.models import ProduceListing
            from equipment.models import Equipment

            ProduceListing.objects.filter(
                seller=user, status__in=[
                    ProduceListing.Status.AVAILABLE,
                    ProduceListing.Status.PARTIALLY_SOLD,
                ]
            ).update(status=ProduceListing.Status.REMOVED)
            Equipment.objects.filter(
                owner=user, status=Equipment.Status.AVAILABLE
            ).update(status=Equipment.Status.MAINTENANCE)
        except Exception:  # pragma: no cover - optional apps are always installed here
            pass

        AccountDeletionRequest.objects.filter(user=user).update(
            status=AccountDeletionRequest.Status.APPROVED,
            reviewed_by=actor,
            reviewed_at=timezone.localtime(),
            review_note=(note or "")[:300],
        )

        from audit.models import AuditEvent
        from audit.services import record

        record(
            AuditEvent.Action.ACCOUNT_DEACTIVATED,
            actor=actor,
            target=user,
            via=AuditEvent.Via.ADMIN if actor else AuditEvent.Via.SYSTEM,
            workspace=FarmerProfile.AccountState.CLOSED,
            detail={
                "account_state": FarmerProfile.AccountState.CLOSED,
                "previous_state": previous_state,
                "reason": (note or "Deletion request approved")[:200],
                "anonymised": True,
            },
            request=request,
        )
    return user


def ensure_farmer(user):
    """Guarantee the base workspace exists (covers accounts made before roles shipped)."""
    if not UserRole.objects.filter(user=user, role=DEFAULT_ROLE).exists():
        UserRole.objects.create(user=user, role=DEFAULT_ROLE)
    return user


def create_account(username: str, email: str, password: str, role: str = DEFAULT_ROLE, **extra) -> User:
    """Create a user with exactly one self-service workspace."""
    user = User.objects.create_user(username=username, email=email, password=password, **extra)
    UserRole.objects.update_or_create(user=user, role=role, defaults={"is_approved": True})
    if role != DEFAULT_ROLE:
        ensure_farmer(user)
    profile, _ = FarmerProfile.objects.get_or_create(user=user)
    profile.active_role = role
    profile.save(update_fields=["active_role", "updated_at"])
    return user
