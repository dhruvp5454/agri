"""Field officer workspace dashboard.

Every number is a live `Count` or `distinct` count over this installation's own SQLite rows,
scoped to the caller as the officer on the row. An account that was just granted the Field
Officer workspace reads real zeros - there is no plausible-looking number to fall back to,
and a count over no rows is reported as 0.

The dashboard counts the officer's own diary: visits they are booked on, observations they
recorded, follow-ups assigned to them. `today` arrives through the registry contract
(`build(user, today)`) and is what makes "scheduled" and "overdue" mean something rather
than being a status name.

Administrator-wide platform numbers are `dashboards/services.py`'s job; nothing here widens
the scope for an admin who happens to open this workspace.
"""
from __future__ import annotations

from accounts.models import Role
from dashboards.registry import metric, register

#: The focus card holds five rows; anything past that belongs on the pages themselves.
FOCUS_LIMIT = 5


@register(Role.FIELD_OFFICER)
def build(user, today):
    """Metrics plus the five rows that need this officer next."""
    from field_operations import services
    from field_operations.models import CropObservation, FieldVisit, FollowUpTask

    visits = FieldVisit.objects.filter(officer=user)
    done = visits.filter(status=FieldVisit.Status.COMPLETED)
    observations = CropObservation.objects.filter(recorded_by=user)
    follow_ups = FollowUpTask.objects.filter(assigned_to=user)
    unresolved = follow_ups.filter(status__in=services.FOLLOW_UP_UNRESOLVED_STATUSES)

    due_visits = list(
        visits.filter(status__in=services.VISIT_OPEN_STATUSES, scheduled_date__gte=today)
             .select_related("farmer").order_by("scheduled_date", "slot", "id")[:FOCUS_LIMIT]
    )
    late = list(
        unresolved.filter(due_date__lt=today).select_related("farmer")
                  .order_by("due_date", "id")[:FOCUS_LIMIT]
    )
    # Overdue work leads because it is already late; the visits after it are the diary,
    # and a flagged observation with no task raised against it is the thing nobody owns yet.
    waiting = list(
        observations.filter(follow_up_required=True, follow_ups__isnull=True)
                    .select_related("farm").order_by("-observed_on", "-created_at")
                    [:FOCUS_LIMIT]
    )

    items = []
    for task in late:
        items.append({
            "label": task.title,
            "hint": f"Overdue since {task.due_date} - owed to {task.farmer.username}",
            "to": "/field/follow-ups",
        })
    for visit in due_visits:
        items.append({
            "label": f"{visit.purpose} at {visit.village}",
            "hint": (f"{visit.scheduled_date} ({visit.get_slot_display().lower()}) with "
                     f"{visit.farmer.username}"),
            "to": "/field/visits",
        })
    for observation in waiting:
        items.append({
            "label": f"{observation.get_observation_type_display()} on {observation.crop}",
            "hint": (f"{observation.severity} severity at {observation.farm.name} on "
                     f"{observation.observed_on} - no follow-up raised yet"),
            "to": "/field/observations",
        })

    return {
        "metrics": [
            metric("visits_scheduled", "Visits to make",
                   visits.filter(status=FieldVisit.Status.SCHEDULED).count(),
                   "scheduled and not started yet"),
            metric("visits_done", "Visits completed", done.count(),
                   "each one has the outcome its officer wrote"),
            metric("observations_recorded", "Observations recorded", observations.count(),
                   "readings you recorded on any farm"),
            metric("high_severity", "High-severity observations",
                   observations.filter(severity=CropObservation.Severity.HIGH).count(),
                   "the field problems that should not wait"),
            metric("open_follow_ups", "Follow-ups open",
                   follow_ups.filter(status__in=[FollowUpTask.Status.OPEN,
                                                 FollowUpTask.Status.IN_PROGRESS]).count(),
                   "still owed, whether or not they are late"),
            metric("overdue_follow_ups", "Follow-ups overdue",
                   unresolved.filter(due_date__lt=today).count(),
                   f"past their due date as of {today.isoformat()}"),
            metric("farmers_visited", "Farmers visited",
                   done.values("farmer").distinct().count(),
                   "distinct farmers whose visits you completed"),
            metric("villages_covered", "Villages covered",
                   done.values("village").distinct().count(),
                   "distinct villages among your completed visits"),
        ],
        "focus": {
            "title": "What needs you next",
            "items": items[:FOCUS_LIMIT],
        },
    }
