"""The four kinds of AgriSathi administrator and how a person is assigned one.

Tiers are Django group memberships, so an existing administrator who predates this
module simply defaults to Operations - nobody is locked out by an upgrade, and nobody
gains power by editing a client-side menu.
"""
from __future__ import annotations

from django.db import models

from accounts.models import Role
from accounts.services import is_platform_admin


class Tier(models.TextChoices):
    SUPER = "super_admin", "Super Admin"
    OPERATIONS = "operations_admin", "Operations Admin"
    CONTENT = "content_admin", "Content Admin"
    AI_SYSTEM = "ai_system_admin", "AI / System Admin"


#: What each remit is responsible for, shown to administrators and in the options API.
REMIT = {
    Tier.SUPER: "Platform settings, administrator accounts and every other remit.",
    Tier.OPERATIONS: "Users, verifications, listings, bookings and support queues.",
    Tier.CONTENT: "Guides, schemes, educational material and announcements.",
    Tier.AI_SYSTEM: "Model versions, integrations, usage limits and technical errors.",
}


def remit_of(tier: str) -> str:
    """A plain function, not a property on the enum: TextChoices members are values."""
    return REMIT.get(tier, "No remit recorded for this account.")

GROUP_PREFIX = "AgriSathi admin / "

ALL_TIERS = [Tier.SUPER, Tier.OPERATIONS, Tier.CONTENT, Tier.AI_SYSTEM]


def group_name(tier: str) -> str:
    return f"{GROUP_PREFIX}{Tier(tier).label}"


def admin_groups() -> dict[str, str]:
    """tier value -> group name, for seeding and for the settings screen."""
    return {tier: group_name(tier) for tier in ALL_TIERS}


def ensure_groups():
    """Create the four administrator groups if they are missing. Idempotent."""
    from django.contrib.auth.models import Group

    created = []
    for tier, name in admin_groups().items():
        group, made = Group.objects.get_or_create(name=name)
        if made:
            created.append(tier)
    return created


def tiers_of(user) -> list[str]:
    """Every administrator remit this account holds, most privileged first."""
    if not getattr(user, "pk", None) or not is_platform_admin(user):
        return []
    if user.is_superuser:
        return list(ALL_TIERS)
    names = set(user.groups.values_list("name", flat=True))
    held = [tier for tier, group in admin_groups().items() if group in names]
    return held or [Tier.OPERATIONS]


def has_tier(user, *tiers: str) -> bool:
    """A Super Admin satisfies every remit, so gates only need to name the minimum."""
    held = tiers_of(user)
    if Tier.SUPER in held:
        return True
    return any(tier in held for tier in tiers)


def set_tier(user, tier: str, *, keep: tuple[str, ...] = ()):
    """Move an account to exactly one named remit (plus any listed in `keep`).

    Assigning a tier never touches `is_superuser`: a Super Admin gets the AgriSathi
    remits through the group, which keeps Django's own escape-hatch flag meaningful.
    """
    from django.contrib.auth.models import Group

    if tier not in Tier.values:
        raise ValueError(f"'{tier}' is not an administrator remit.")
    ensure_groups()
    wanted = {group_name(tier), *(group_name(t) for t in keep)}
    owned = set(admin_groups().values())
    current = set(user.groups.values_list("name", flat=True))
    # Only AgriSathi's own admin groups are touched; unrelated groups stay as they are.
    for name in owned - wanted:
        if name in current:
            user.groups.remove(Group.objects.get(name=name))
    for name in wanted:
        group = Group.objects.get(name=name)
        if group not in current:
            user.groups.add(group)
    # The ADMIN workspace must exist for the remit to mean anything.
    from accounts.services import grant_role

    grant_role(user, Role.ADMIN, granted_by=None, is_approved=True, note=f"tier:{tier}")
    return tiers_of(user)
