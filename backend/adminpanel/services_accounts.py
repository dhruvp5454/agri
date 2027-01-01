"""Account search and the state changes an administrator may make.

Every function here returns plain dicts and raises `AdminActionError` for anything a
person should not be able to do. Views translate that into the platform's JSON error shape.
No password field, token or private record text is ever read out of a row for a response.
"""
from __future__ import annotations

from django.apps import apps
from django.contrib.auth.models import User
from django.db.models import Q
from django.utils import timezone

from accounts.models import FarmerProfile, Role, UserRole
from accounts.services import approved_roles, grant_role, has_role, revoke_role
from adminpanel.tiers import Tier, has_tier


class AdminActionError(Exception):
    """A refused administrative action, with the message the client should show."""

    def __init__(self, message, *, code="admin_action_refused", status_code=400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


#: Which audit action each account state maps to, and whether login is blocked.
STATE_CHANGES = {
    FarmerProfile.AccountState.SUSPENDED: {
        "audit": "account_suspended",
        "is_active": False,
        "letter": "This account cannot sign in until an administrator reinstates it.",
    },
    FarmerProfile.AccountState.DEACTIVATED: {
        "audit": "account_deactivated",
        "is_active": False,
        "letter": "This account is closed. Records it produced are kept.",
    },
    FarmerProfile.AccountState.ACTIVE: {
        "audit": "account_reinstated",
        "is_active": True,
        "letter": "This account can sign in again.",
    },
    FarmerProfile.AccountState.CLOSED: {
        "audit": "account_closed",
        "is_active": False,
        "letter": "This account was closed at its owner's request. Records it produced are kept.",
    },
}

#: Record types listed on an account's activity row. Counts only - never content.
#: Each entry names the lookups that tie a record to this person, ORed together, so a
#: user who is both a buyer and a seller sees one honest total.
ACTIVITY_MODELS = (
    ("farms owned", "farms.Farm", ("owner",)),
    ("crop records", "crops.Crop", ("farm__owner",)),
    ("produce listings", "marketplace.ProduceListing", ("seller",)),
    ("orders", "orders.Order", ("buyer", "seller")),
    ("equipment bookings", "equipment.Booking", ("renter", "equipment__owner")),
    ("consultations", "consultations.ConsultationRequest", ("farmer", "assigned_to")),
    ("support tickets", "support.Ticket", ("requester", "assignee")),
    ("soil tests", "soil.SoilTest", ("farmer",)),
    ("disease analyses", "disease_detection.Prediction", ("farmer",)),
)


def user_queryset(*, search="", role="", state="", language="", verified="", days=None):
    """Every account, annotated with what an administrator filters on.

    `state` is the AgriSathi label, not Django's boolean: an account can be active in
    Django and still hold a pending verification, so both are searchable separately.
    """
    qs = User.objects.select_related("profile").prefetch_related("role_grants").distinct()

    if search:
        needle = Q(username__icontains=search) | Q(email__icontains=search) | Q(
            profile__full_name__icontains=search
        ) | Q(profile__phone__icontains=search) | Q(profile__location__icontains=search)
        qs = qs.filter(needle)
    if role:
        if role not in Role.values:
            raise AdminActionError(
                f"'{role}' is not a workspace AgriSathi offers.", code="unknown_role"
            )
        qs = qs.filter(role_grants__role=role)
    if state:
        if state not in FarmerProfile.AccountState.values:
            raise AdminActionError(
                f"'{state}' is not an account state.", code="unknown_state"
            )
        qs = qs.filter(profile__account_state=state)
    if language:
        qs = qs.filter(profile__preferred_language=language)
    if verified == "pending":
        qs = qs.filter(role_grants__is_approved=False)
    elif verified == "expired":
        qs = qs.filter(
            role_grants__is_approved=True,
            role_grants__expires_at__isnull=False,
            role_grants__expires_at__lt=timezone.localdate(),
        )
    elif verified == "never_reviewed":
        qs = qs.filter(role_grants__verified_at__isnull=True)
    if days:
        qs = qs.filter(date_joined__gte=timezone.now() - timezone.timedelta(days=int(days)))
    return qs.order_by("-date_joined")


def account_detail(user) -> dict:
    """One account, as an administrator sees it: identity, remits, verification, activity.

    Activity is a count per record type. A farmer's messages, photos and conversations are
    not reachable from here by design.
    """
    from django.apps import apps as django_apps

    profile = getattr(user, "profile", None)
    grants = list(UserRole.objects.filter(user=user).select_related("user"))
    activity = []
    for label, model_ref, lookups in ACTIVITY_MODELS:
        try:
            model = django_apps.get_model(*model_ref.split("."))
        except LookupError:  # pragma: no cover - these apps ship together
            continue
        predicate = Q(**{lookups[0]: user})
        for lookup in lookups[1:]:
            predicate |= Q(**{lookup: user})
        activity.append({"label": label, "count": model.objects.filter(predicate).count()})
    return {
        "id": user.pk,
        "username": user.username,
        "email": user.email,
        "date_joined": user.date_joined,
        "last_login": user.last_login,
        "is_active": user.is_active,
        "is_superuser": user.is_superuser,
        "full_name": profile.full_name if profile else "",
        "phone": profile.phone if profile else "",
        "location": profile.location if profile else "",
        "state": profile.state if profile else "",
        "preferred_language": profile.preferred_language if profile else "",
        "account_state": profile.account_state if profile else FarmerProfile.AccountState.ACTIVE,
        "account_state_reason": profile.account_state_reason if profile else "",
        "account_state_changed_at": profile.account_state_changed_at if profile else None,
        "profile_completion": profile.completion_percent if profile else 0,
        "active_role": profile.active_role if profile else "",
        "usable_roles": approved_roles(user),
        "grants": [
            {
                "id": grant.pk,
                "role": grant.role,
                "role_label": grant.get_role_display(),
                "is_approved": grant.is_approved,
                "expired": grant.expired,
                "verified_at": grant.verified_at,
                "expires_at": grant.expires_at,
                "note": grant.note,
                "granted_by": grant.granted_by.username if grant.granted_by else "",
                "created_at": grant.created_at,
            }
            for grant in grants
        ],
        "admin_tiers": _tiers_for_admin(user),
        "activity": activity,
    }


def _tiers_for_admin(user) -> list[str]:
    from adminpanel.tiers import tiers_of

    return tiers_of(user)


def set_account_state(user, state: str, *, reason: str, actor, request=None) -> dict:
    """Suspend, deactivate or reinstate an account - and say why in the trail.

    Two lockout guards: nobody can switch off their own account from inside it, and an
    administrator without the Super remit cannot switch off a Django superuser, which
    would otherwise let operations staff lock the platform's owner out.
    """
    profile, _ = FarmerProfile.objects.get_or_create(user=user)
    if state == FarmerProfile.AccountState.DELETION_REQUESTED:
        raise AdminActionError(
            "Deletion is requested by the account holder. Decide it from the deletion queue.",
            code="owner_initiated_state",
        )
    if state not in STATE_CHANGES:
        raise AdminActionError(f"'{state}' is not an account state.", code="unknown_state")
    if not (reason or "").strip():
        raise AdminActionError(
            "A reason is required so the trail records why this account changed.",
            code="reason_required",
        )
    if actor is not None and user.pk == actor.pk and state != FarmerProfile.AccountState.ACTIVE:
        raise AdminActionError(
            "You cannot suspend or deactivate your own account.", code="self_lockout"
        )
    if user.is_superuser and not (actor and actor.is_superuser):
        raise AdminActionError(
            "Only a superuser may change the state of a superuser account.",
            code="privileged_target",
            status_code=403,
        )

    change = STATE_CHANGES[state]
    previous = profile.account_state
    profile.account_state = state
    profile.account_state_reason = reason.strip()[:300]
    profile.account_state_changed_at = timezone.localtime()
    profile.save(
        update_fields=["account_state", "account_state_reason", "account_state_changed_at",
                       "updated_at"]
    )
    if user.is_active != change["is_active"]:
        user.is_active = change["is_active"]
        user.save(update_fields=["is_active"])

    from audit.models import AuditEvent
    from audit.services import record

    record(
        change["audit"],
        actor=actor,
        target=user,
        workspace=state,
        detail={
            "account_state": state,
            "previous_state": previous,
            "reason": reason.strip()[:200],
            "sign_in_allowed": change["is_active"],
        },
        request=request,
    )
    return {
        "id": user.pk,
        "username": user.username,
        "account_state": state,
        "previous_state": previous,
        "is_active": user.is_active,
        "meaning": change["letter"],
        "reason": profile.account_state_reason,
        "changed_at": profile.account_state_changed_at,
    }


def grant_workspace(user, role: str, *, actor, note: str = "", approved: bool = True) -> dict:
    """Hand out a workspace. The Administrator workspace needs the Super remit."""
    if role not in Role.values:
        raise AdminActionError(f"'{role}' is not a workspace AgriSathi offers.",
                               code="unknown_role")
    if role == Role.ADMIN and not has_tier(actor, Tier.SUPER):
        # Including the case where the target is the caller: a person without the Super
        # remit cannot hand the Administrator workspace to anyone, themselves included.
        raise AdminActionError(
            "Only a Super Admin may grant the Administrator workspace.",
            code="administrator_grant_requires_super",
            status_code=403,
        )
    grant = grant_role(user, role, granted_by=actor, is_approved=approved, note=note or "")
    return {
        "id": grant.pk,
        "role": grant.role,
        "role_label": grant.get_role_display(),
        "is_approved": grant.is_approved,
        "username": user.username,
        "note": grant.note,
    }


def revoke_workspace(user, role: str, *, actor, request=None, reason: str = "") -> dict:
    """Take a workspace away, refusing the two moves that would lock the platform."""
    if role not in Role.values:
        raise AdminActionError(f"'{role}' is not a workspace AgriSathi offers.",
                               code="unknown_role")
    if role == Role.ADMIN and not has_tier(actor, Tier.SUPER):
        raise AdminActionError(
            "Only a Super Admin may revoke the Administrator workspace.",
            code="administrator_revoke_requires_super",
            status_code=403,
        )
    if role == Role.ADMIN and user.pk == getattr(actor, "pk", None):
        raise AdminActionError(
            "You cannot revoke your own Administrator workspace.", code="self_lockout"
        )
    if not has_role(user, role) and not UserRole.objects.filter(user=user, role=role).exists():
        raise AdminActionError(
            f"{user.username} does not hold the {Role(role).label} workspace.",
            code="role_not_held",
            status_code=404,
        )
    remaining = UserRole.objects.filter(user=user).exclude(role=role).count()
    if remaining == 0:
        raise AdminActionError(
            "This is the account's only workspace. Change its state instead of leaving it "
            "with no dashboard at all.",
            code="last_workspace",
        )
    removed = revoke_role(user, role, revoked_by=actor)
    if reason:
        from audit.models import AuditEvent
        from audit.services import record

        record(
            AuditEvent.Action.ROLE_REVOKED,
            actor=actor,
            target=user,
            workspace=role,
            detail={"role": role, "reason": reason[:200]},
            request=request,
        )
    return {"username": user.username, "role": role, "removed": removed}


def list_deletion_requests(*, status: str | None = None) -> list[dict]:
    """The owner-initiated closure queue, with only the fields a reviewer needs."""
    from accounts.models import AccountDeletionRequest

    qs = AccountDeletionRequest.objects.select_related(
        "user", "user__profile", "reviewed_by").order_by("-created_at")
    if status:
        if status not in AccountDeletionRequest.Status.values:
            raise AdminActionError(f"'{status}' is not a deletion status.",
                                   code="unknown_status")
        qs = qs.filter(status=status)
    rows = []
    for record in qs:
        profile = getattr(record.user, "profile", None)
        rows.append({
            "id": record.pk,
            "username": record.user.username,
            "email": record.user.email,
            "is_active": record.user.is_active,
            "account_state": profile.account_state if profile else "",
            "reason": record.reason,
            "status": record.status,
            "status_label": record.get_status_display(),
            "created_at": record.created_at,
            "requested_at": record.created_at,
            "reviewed_by": record.reviewed_by.username if record.reviewed_by else "",
            "reviewed_at": record.reviewed_at,
            "review_note": record.review_note,
            "records_kept": _activity_counts(record.user),
        })
    return rows


def _activity_counts(user) -> list[dict]:
    """Counts only, so a reviewer can see what closing the account will retain."""
    counts = []
    for label, model_label, lookups in ACTIVITY_MODELS:
        model = apps.get_model(model_label)
        query = Q()
        for lookup in lookups:
            query |= Q(**{lookup: user})
        counts.append({"label": label, "count": model.objects.filter(query).count()})
    return counts


def decide_deletion_request(request_id, *, decision: str, reason: str, actor,
                            request=None) -> dict:
    """Approve (anonymise + close) or decline an owner's deletion request.

    Approval never deletes order, booking, claim or audit rows - it keeps financial
    history answerable while removing the person's identifying profile fields.
    """
    from django.utils import timezone as _tz

    from accounts.models import AccountDeletionRequest
    from accounts.services import close_account

    if not (reason or "").strip():
        raise AdminActionError(
            "A reason is required so the trail records why this request was decided.",
            code="reason_required",
        )
    if decision not in ("approve", "reject"):
        raise AdminActionError("Decision must be approve or reject.",
                               code="unknown_decision")
    try:
        record = AccountDeletionRequest.objects.select_related("user").get(pk=request_id)
    except AccountDeletionRequest.DoesNotExist:
        raise AdminActionError("No deletion request with that id.", code="not_found",
                               status_code=404)
    if record.status != AccountDeletionRequest.Status.PENDING:
        raise AdminActionError(
            f"This request is already {record.get_status_display().lower()}.",
            code="already_decided",
        )
    user = record.user
    if user.pk == getattr(actor, "pk", None):
        raise AdminActionError(
            "You cannot decide your own deletion request.", code="self_decision")

    if decision == "approve":
        close_account(user, actor=actor, note=reason, request=request)
        return {
            "id": record.pk,
            "username": user.username,
            "decision": "approve",
            "status": AccountDeletionRequest.Status.APPROVED,
            "message": "Account closed and anonymised. Business records were kept.",
        }

    record.status = AccountDeletionRequest.Status.REJECTED
    record.reviewed_by = actor
    record.reviewed_at = _tz.localtime()
    record.review_note = reason.strip()[:300]
    record.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note",
                               "updated_at"])
    profile, _ = FarmerProfile.objects.get_or_create(user=user)
    profile.account_state = FarmerProfile.AccountState.ACTIVE
    profile.account_state_reason = (
        f"Deletion request declined: {reason.strip()}"[:300])
    profile.account_state_changed_at = _tz.localtime()
    profile.save(update_fields=["account_state", "account_state_reason",
                                "account_state_changed_at", "updated_at"])

    from audit.models import AuditEvent
    from audit.services import record as audit_record

    audit_record(
        AuditEvent.Action.ACCOUNT_DELETION_REJECTED,
        actor=actor,
        target=user,
        detail={"reason": reason.strip()[:200]},
        request=request,
    )
    return {
        "id": record.pk,
        "username": user.username,
        "decision": "reject",
        "status": AccountDeletionRequest.Status.REJECTED,
        "message": "Deletion request declined. The account can keep signing in.",
    }
