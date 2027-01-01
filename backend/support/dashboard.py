"""Support workspace dashboard.

An agent sees their own queue - the tickets assigned to them plus the unassigned ones
anybody could pick up; an AgriSathi administrator sees the whole platform. Every value is
a live count over those rows, so an account with nothing to work reads zeros rather than a
plausible number.

`avg_resolution_hours` is the arithmetic mean of the tickets that were actually resolved
inside this scope. When none were, it is 0.0 and the hint says so, because a queue that has
never finished a ticket has no resolution speed to report.
"""
from __future__ import annotations

from django.db.models import Case, IntegerField, Q, Value, When
from django.utils import timezone

from accounts.models import Role
from dashboards.registry import metric, register

#: Urgent first, then the rest. Sorting the priority strings alphabetically would put
#: `high` above `urgent` and `low` above `high`, which is the opposite of a queue.
PRIORITY_RANK = Case(
    When(priority="urgent", then=Value(0)),
    When(priority="high", then=Value(1)),
    When(priority="normal", then=Value(2)),
    default=Value(3),
    output_field=IntegerField(),
)

#: The five rows the focus panel needs, plus the two display fields the panel renders.
FOCUS_LIMIT = 5


def _hours(value):
    """Two decimal places as a float - the same treatment `dashboards.services` gives money."""
    return round(float(value or 0), 2)


@register(Role.SUPPORT)
def build(user, today):
    """Counts over this agent's queue, and over every ticket for an administrator.

    `today` is part of the registry contract; only `messages_today` uses it, as the start of
    the local day, because "posted today" is a clock fact rather than a status.
    """
    from accounts.services import is_platform_admin
    from support.models import Ticket, TicketMessage
    from support.services import OPEN_STATUSES, is_staff_actor

    Status = Ticket.Status
    tickets = Ticket.objects.select_related("requester", "assignee")
    if is_platform_admin(user):
        scope = "every ticket on the platform"
    elif is_staff_actor(user):
        # An agent works what is theirs plus what nobody has claimed yet.
        tickets = tickets.filter(Q(assignee=user) | Q(assignee__isnull=True))
        scope = "your queue"
    else:
        # Reached only by a caller without the workspace; show them their own rows.
        tickets = tickets.filter(requester=user)
        scope = "your own tickets"

    live = tickets.filter(status__in=OPEN_STATUSES)
    resolved = tickets.filter(status=Status.RESOLVED)
    messages = TicketMessage.objects.filter(ticket__in=tickets)
    day_start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)

    durations = [_hours(t.resolution_hours) for t in resolved if t.resolved_at is not None]
    average = round(sum(durations) / len(durations), 2) if durations else 0.0

    focus = [
        {
            "id": row.id,
            "code": row.code,
            "title": row.title,
            "status": row.status,
            "status_display": row.get_status_display(),
            "priority": row.priority,
            "priority_display": row.get_priority_display(),
            "category": row.category,
            "requester": row.requester.username,
            "assignee": row.assignee.username if row.assignee else None,
            "created_at": row.created_at,
            "waiting_hours": _hours((timezone.now() - row.created_at).total_seconds() / 3600),
            "label": f"{row.code} - {row.title}",
            "hint": f"{row.get_priority_display()} priority, {row.get_status_display()},"
                    f" raised {timezone.localtime(row.created_at):%d %b %Y}"
                    + ("" if row.assignee else ", still unassigned"),
            "to": "/support/tickets",
        }
        for row in live.order_by(PRIORITY_RANK, "created_at")[:FOCUS_LIMIT]
    ]

    return {
        "metrics": [
            metric("open_tickets", "Open tickets",
                   tickets.filter(status=Status.OPEN).count(),
                   "raised and nobody has picked them up yet"),
            metric("unassigned_tickets", "Waiting to be claimed",
                   live.filter(assignee__isnull=True).count(),
                   "any support agent can take these"),
            metric("in_progress_tickets", "Being worked",
                   tickets.filter(status=Status.IN_PROGRESS).count()),
            metric("pending_user_tickets", "Waiting on the requester",
                   tickets.filter(status=Status.PENDING_USER).count(),
                   "an answer is owed to the queue, not by it"),
            metric("resolved_tickets", "Resolved", resolved.count(),
                   "resolved and waiting to be closed"),
            metric("urgent_tickets", "Urgent and still in the queue",
                   live.filter(priority=Ticket.Priority.URGENT).count(),
                   "only staff can mark a ticket urgent"),
            metric("internal_notes", "Staff-only notes",
                   messages.filter(is_internal=True).count(),
                   "never shown to the requester"),
            metric("messages_today", "Messages today",
                   messages.filter(created_at__gte=day_start).count(),
                   "since local midnight"),
            metric("avg_resolution_hours", "Average hours to resolve", average,
                   (f"mean over {len(durations)} resolved tickets in {scope}" if durations
                    else f"no resolved tickets in {scope} to average yet")),
        ],
        "focus": {
            "title": f"Most urgent tickets in {scope}",
            "tickets": focus,
        },
    }
