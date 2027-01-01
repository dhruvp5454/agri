"""The approval queue: which workspace grants need a decision, and what is decided.

AgriSathi has no document store, so this queue does not pretend to show one. What it shows
instead is real, and what a decision is actually made on: how the account registered, how
complete its profile is, whether it is contactable, and the work it has already done on the
platform in that role. Each decision writes a dated reason that survives the grant itself.
"""
from __future__ import annotations

from django.utils import timezone

from accounts.models import FarmerProfile, Role, UserRole
from accounts.services import set_grant_approval
from adminpanel.models import VerificationDecision
from adminpanel.services_accounts import AdminActionError

#: Workspaces an administrator is expected to vet. The Administrator workspace is not
#: listed because granting it is a Super Admin act, not a verification queue item.
REVIEWABLE_ROLES = [
    Role.EXPERT,
    Role.EQUIPMENT,
    Role.TRANSPORTER,
    Role.WAREHOUSE,
    Role.COOPERATIVE,
    Role.FIELD_OFFICER,
    Role.SUPPORT,
]

#: Proof a person has already produced in this role, counted live. There is no uploaded
#: document anywhere in AgriSathi, so this is the honest substitute for "qualification
#: review" and is labelled as such in the UI rather than presented as a certificate check.
ROLE_EVIDENCE = {
    Role.EXPERT: (
        ("Articles published", "learning.Article", ("author",), {"published": True}),
        ("Community answers", "community.Reply", ("author",), {}),
        ("Answers accepted", "community.Reply", ("author",), {"is_accepted_answer": True}),
        ("Consultations completed", "consultations.ConsultationRequest",
         ("assigned_to",), {"status": "completed"}),
    ),
    Role.EQUIPMENT: (
        ("Machines listed", "equipment.Equipment", ("owner",), {}),
        ("Bookings completed", "equipment.Booking", ("equipment__owner",),
         {"status": "completed"}),
    ),
    Role.COOPERATIVE: (
        ("Societies managed", "cooperatives.Cooperative", ("manager",), {}),
    ),
    Role.TRANSPORTER: (
        ("Vehicles listed", "logistics.Vehicle", ("owner",), {}),
    ),
    Role.WAREHOUSE: (
        ("Storage sites listed", "warehouse.StorageFacility", ("owner",), {}),
    ),
    Role.FIELD_OFFICER: (
        ("Field visits completed", "field_operations.FieldVisit", ("officer",),
         {"status": "completed"}),
    ),
    Role.SUPPORT: (
        ("Tickets worked", "support.Ticket", ("assignee",), {}),
    ),
}


def _evidence_for(grant) -> list[dict]:
    from django.apps import apps as django_apps
    from django.db.models import Q

    rows = []
    for label, model_ref, lookups, extra in ROLE_EVIDENCE.get(grant.role, ()):
        try:
            model = django_apps.get_model(*model_ref.split("."))
        except LookupError:
            continue
        predicate = Q(**{lookups[0]: grant.user})
        for lookup in lookups[1:]:
            predicate |= Q(**{lookup: grant.user})
        rows.append({
            "label": label,
            "count": model.objects.filter(predicate, **extra).count(),
        })
    return rows


def grant_row(grant, *, now=None) -> dict:
    """One queue row. Names are read from the account, never from a cached string."""
    profile = FarmerProfile.objects.filter(user=grant.user).first()
    created = grant.created_at
    today = now or timezone.localtime()
    return {
        "id": grant.pk,
        "user_id": grant.user.pk,
        "username": grant.user.username,
        "email": grant.user.email,
        "role": grant.role,
        "role_label": grant.get_role_display(),
        "is_approved": grant.is_approved,
        "expired": grant.expired,
        "note": grant.note,
        "granted_by": grant.granted_by.username if grant.granted_by else "",
        "requested_at": created,
        "waiting_days": max(0, (today - created).days) if created else None,
        "verified_at": grant.verified_at,
        "expires_at": grant.expires_at,
        "account_state": profile.account_state if profile else "",
        "account_state_reason": profile.account_state_reason if profile else "",
        "profile_completion": profile.completion_percent if profile else 0,
        "phone": (profile.phone if profile else "") or "",
        "location": (profile.location if profile else "") or "",
        "state_name": (profile.state if profile else "") or "",
        "language": profile.preferred_language if profile else "",
        "last_login": grant.user.last_login,
        "evidence": _evidence_for(grant),
        "latest_decision": (
            {
                "id": latest.pk,
                "decision": latest.decision,
                "decision_display": latest.get_decision_display(),
                "reason": latest.reason,
                "decided_by": latest.decided_by_label,
                "created_at": latest.created_at,
            }
            if (latest := grant.decisions.first()) is not None else None
        ),
        "decisions": [
            {
                "id": row.pk,
                "decision": row.decision,
                "decision_display": row.get_decision_display(),
                "reason": row.reason,
                "decided_by": row.decided_by_label,
                "expires_on": row.expires_on,
                "created_at": row.created_at,
            }
            for row in grant.decisions.all()[:10]
        ],
    }


def pending_queue(*, role: str = "", search: str = "", waiting_at_least: int = 0):
    """Grants awaiting a first decision, plus approved grants whose credentials lapsed.

    Two different things an administrator acts on, so each row carries `queue`:
    "awaiting_decision" or "recheck_expired".
    """
    today = timezone.localdate()
    qs = (
        UserRole.objects.select_related("user", "granted_by", "user__profile")
        .prefetch_related("decisions")
    )
    if role:
        if role not in Role.values:
            raise AdminActionError(f"'{role}' is not a workspace AgriSathi offers.",
                                   code="unknown_role")
        qs = qs.filter(role=role)
    if search:
        qs = qs.filter(user__username__icontains=search)
    if waiting_at_least:
        # "At least this long waiting" means the request was made on or before this moment.
        ceiling = timezone.localtime() - timezone.timedelta(days=int(waiting_at_least))
        qs = qs.filter(created_at__lte=ceiling)

    awaiting = [grant for grant in qs.filter(is_approved=False) if grant.user_id]
    lapsed = qs.filter(is_approved=True, expires_at__isnull=False, expires_at__lt=today)

    rows = []
    for grant in awaiting:
        row = grant_row(grant)
        row["queue"] = "awaiting_decision"
        rows.append(row)
    for grant in lapsed:
        row = grant_row(grant)
        row["queue"] = "recheck_expired"
        rows.append(row)
    rows.sort(key=lambda r: (r["queue"] != "recheck_expired", -(r["waiting_days"] or 0)))
    return rows


def reviewable_roles() -> list[dict]:
    """The workspaces this queue covers, so React never hardcodes the list."""
    return [
        {"value": role.value, "label": role.label, "has_evidence": role in ROLE_EVIDENCE}
        for role in REVIEWABLE_ROLES
    ]


def decide(grant_id: int, decision: str, *, reason: str, actor, expires_at=None,
           request=None) -> dict:
    """Approve, reject or send back for recheck - always with a written reason."""
    grant = UserRole.objects.select_related("user", "granted_by").filter(pk=grant_id).first()
    if grant is None:
        raise AdminActionError("That grant no longer exists.", code="grant_not_found",
                               status_code=404)
    if decision not in VerificationDecision.Decision.values:
        raise AdminActionError(
            f"'{decision}' is not a decision this centre records.", code="unknown_decision"
        )
    if not (reason or "").strip():
        raise AdminActionError(
            "A reason is required. A decision without one cannot be explained later.",
            code="reason_required",
        )
    if grant.role == Role.ADMIN and getattr(actor, "pk", None) == grant.user_id:
        raise AdminActionError(
            "You cannot decide your own Administrator verification.", code="self_decision"
        )

    approved = decision == VerificationDecision.Decision.APPROVED
    if expires_at in (None, ""):
        parsed_expiry = None
    else:
        from datetime import date, datetime

        if isinstance(expires_at, (date, datetime)) and not isinstance(expires_at, str):
            parsed_expiry = expires_at
        else:
            try:
                parsed_expiry = datetime.strptime(str(expires_at)[:10], "%Y-%m-%d").date()
            except ValueError:
                raise AdminActionError(
                    "The expiry date must look like 2027-03-31.", code="bad_expiry_date"
                ) from None
        if approved and parsed_expiry < timezone.localdate():
            raise AdminActionError(
                "An approval cannot expire in the past. Leave the date blank to approve "
                "without an expiry.",
                code="expiry_in_past",
            )

    note = f"{decision}: {reason.strip()}"[:200]
    set_grant_approval(grant, approved, by=actor, note=note, expires_at=parsed_expiry)

    row = VerificationDecision.objects.create(
        grant=grant,
        role_snapshot=grant.role,
        username_snapshot=grant.user.username,
        decision=decision,
        reason=reason.strip()[:2000],
        expires_on=parsed_expiry,
        decided_by=actor if getattr(actor, "pk", None) else None,
        decided_by_label=getattr(actor, "username", "") or "",
    )

    from audit.models import AuditEvent
    from audit.services import record

    audit_action = {
        VerificationDecision.Decision.APPROVED: AuditEvent.Action.VERIFICATION_APPROVED,
        VerificationDecision.Decision.REJECTED: AuditEvent.Action.VERIFICATION_REJECTED,
        VerificationDecision.Decision.RECHECK_REQUIRED: AuditEvent.Action.VERIFICATION_REJECTED,
    }[decision]
    record(
        audit_action,
        actor=actor,
        target=grant.user,
        workspace=grant.role,
        detail={
            "grant_id": grant.pk,
            "decision": decision,
            "reason": reason.strip()[:200],
            "expires_on": str(parsed_expiry) if parsed_expiry else "",
        },
        request=request,
    )
    return {
        "id": row.pk,
        "grant_id": grant.pk,
        "decision": decision,
        "decision_display": row.get_decision_display(),
        "username": grant.user.username,
        "role": grant.role,
        "is_approved": grant.is_approved,
        "verified_at": grant.verified_at,
        "expires_at": grant.expires_at,
        "reason": row.reason,
    }


def history(*, decision: str = "", role: str = "", search: str = "", limit: int = 200):
    """Every recorded decision, newest first - the verification history the queue writes."""
    qs = VerificationDecision.objects.select_related("grant", "decided_by")
    if decision:
        qs = qs.filter(decision=decision)
    if role:
        qs = qs.filter(role_snapshot=role)
    if search:
        qs = qs.filter(username_snapshot__icontains=search)
    rows = []
    for row in qs[:limit]:
        rows.append(
            {
                "id": row.pk,
                "grant_id": row.grant_id,
                "username": row.username_snapshot,
                "role": row.role_snapshot,
                "role_label": Role(row.role_snapshot).label if row.role_snapshot in Role.values else row.role_snapshot,
                "decision": row.decision,
                "decision_display": row.get_decision_display(),
                "reason": row.reason,
                "expires_on": row.expires_on,
                "decided_by": row.decided_by_label,
                "created_at": row.created_at,
                "grant_still_exists": row.grant_id is not None,
            }
        )
    return rows


def queue_counts() -> dict:
    """Header numbers for the approval centre, all live."""
    today = timezone.localdate()
    return {
        "awaiting_decision": UserRole.objects.filter(is_approved=False).count(),
        "recheck_expired": UserRole.objects.filter(
            is_approved=True, expires_at__isnull=False, expires_at__lt=today
        ).count(),
        "never_reviewed": UserRole.objects.filter(
            is_approved=True, verified_at__isnull=True
        ).count(),
        "decisions_recorded": VerificationDecision.objects.count(),
        "expiring_within_30_days": UserRole.objects.filter(
            is_approved=True,
            expires_at__isnull=False,
            expires_at__gte=today,
            expires_at__lte=today + timezone.timedelta(days=30),
        ).count(),
    }
