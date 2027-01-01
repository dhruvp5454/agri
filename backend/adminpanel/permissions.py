"""Administrator remits enforced on the server for every admin-panel endpoint."""
from __future__ import annotations

from rest_framework.permissions import BasePermission

from accounts.services import is_platform_admin
from adminpanel.tiers import Tier, has_tier, remit_of, tiers_of


class AdminTierPermission(BasePermission):
    """Require the Admin workspace plus at least one of the named remits.

    Set `tiers` on a subclass or `admin_tiers` on the view. Listing no remits means any
    administrator passes, which is what the read-only monitoring screens use.
    """

    tiers: tuple = ()

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated) or not is_platform_admin(user):
            self.message = "AgriSathi administrators only."
            return False
        allowed = tuple(self.tiers) or tuple(getattr(view, "admin_tiers", ()))
        if not allowed:
            return True
        if not has_tier(user, *allowed):
            labels = ", ".join(Tier(tier).label for tier in allowed)
            self.message = f"This action needs one of these remits: {labels}."
            return False
        return True


class CanReadAdmin(AdminTierPermission):
    """Any administrator remit - the monitoring and reporting screens."""


class CanManageAccounts(AdminTierPermission):
    tiers = (Tier.SUPER, Tier.OPERATIONS)


class CanDecideVerifications(AdminTierPermission):
    tiers = (Tier.SUPER, Tier.OPERATIONS)


class CanModerateCatalogue(AdminTierPermission):
    tiers = (Tier.SUPER, Tier.OPERATIONS)


class CanPublishContent(AdminTierPermission):
    """Declared for the community and article moderation screens, which are not built yet.

    No endpoint requires it today, so holding it changes nothing but what `/admin/me/` reports.
    """

    tiers = (Tier.SUPER, Tier.CONTENT)


class CanConfigureAi(AdminTierPermission):
    """Declared for the model-configuration screen; the AI endpoints are read-only today."""

    tiers = (Tier.SUPER, Tier.AI_SYSTEM)


class CanManageAdministrators(AdminTierPermission):
    """Only a Super Admin may change who holds which remit."""

    tiers = (Tier.SUPER,)


def remit_payload(user) -> dict:
    """What the current administrator is allowed to do, so React renders nothing it can't use."""
    held = tiers_of(user)
    return {
        "tiers": [{"value": tier, "label": Tier(tier).label, "remit": remit_of(tier)}
                  for tier in held],
        "can_manage_accounts": has_tier(user, Tier.SUPER, Tier.OPERATIONS),
        "can_decide_verifications": has_tier(user, Tier.SUPER, Tier.OPERATIONS),
        "can_moderate_catalogue": has_tier(user, Tier.SUPER, Tier.OPERATIONS),
        "can_publish_content": has_tier(user, Tier.SUPER, Tier.CONTENT),
        "can_configure_ai": has_tier(user, Tier.SUPER, Tier.AI_SYSTEM),
        "can_manage_administrators": has_tier(user, Tier.SUPER),
    }
