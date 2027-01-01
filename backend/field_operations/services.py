"""Visit booking, observation recording and the two status machines.

Both sides of a field visit are authorised here, on the locked row, never from a claim in
the request body. `VISIT_TRANSITIONS` and `FOLLOW_UP_TRANSITIONS` are the only legal status
graphs: an illegal move is a ValidationError (400) and acting on somebody else's row is a
PermissionDenied (403). The graphs are deliberately narrower than the buttons in React -
a scheduled visit cannot be completed without being started, and a completed or cancelled
row is finished for everybody, including an administrator.

`village` falls back to the farm's own address and then to the farmer's profile, so an
officer who picked a farm does not retype it; when neither has one the request is refused
rather than filled in with a guess.

SQLite has no row locks in production but `_lock` below is the project's `select_for_update`
pattern (see `logistics/services.py`), so the same code is safe on a backend that has them.
"""
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import FarmerProfile
from accounts.services import is_platform_admin
from field_operations.models import (CropObservation, FieldVisit, FollowUpTask,
                                     follow_up_problems, observation_problems,
                                     visit_problems)
from farms.models import Farm
from notifications.services import notify

#: In-app pages the notifications point at; these routes exist in `layouts/nav.js`.
VISIT_LINK = "/field/visits"
OBSERVATION_LINK = "/field/observations"
FOLLOW_UP_LINK = "/field/follow-ups"

VISIT_TRANSITIONS = {
    FieldVisit.Status.SCHEDULED: {FieldVisit.Status.IN_PROGRESS, FieldVisit.Status.CANCELLED},
    FieldVisit.Status.IN_PROGRESS: {FieldVisit.Status.COMPLETED, FieldVisit.Status.CANCELLED},
    FieldVisit.Status.COMPLETED: set(),
    FieldVisit.Status.CANCELLED: set(),
}

FOLLOW_UP_TRANSITIONS = {
    FollowUpTask.Status.OPEN: {FollowUpTask.Status.IN_PROGRESS, FollowUpTask.Status.CANCELLED},
    FollowUpTask.Status.IN_PROGRESS: {FollowUpTask.Status.DONE, FollowUpTask.Status.CANCELLED},
    FollowUpTask.Status.DONE: set(),
    FollowUpTask.Status.CANCELLED: set(),
}

#: A visit that is still on somebody's diary.
VISIT_OPEN_STATUSES = [FieldVisit.Status.SCHEDULED, FieldVisit.Status.IN_PROGRESS]
#: A follow-up that is still owed; `is_overdue` is measured against these two.
FOLLOW_UP_UNRESOLVED_STATUSES = [FollowUpTask.Status.OPEN, FollowUpTask.Status.IN_PROGRESS]

#: The only columns a PATCH on a visit may move. `farmer`/`farm` are fixed after booking -
#: a different farmer or farm is a different visit, not an edit of this one.
VISIT_EDITABLE = ("village", "scheduled_date", "slot", "purpose", "description")
OBSERVATION_EDITABLE = ("visit", "crop", "observation_type", "severity", "notes",
                        "observed_on", "follow_up_required")
FOLLOW_UP_EDITABLE = ("title", "description", "farm", "observation", "assigned_to",
                      "due_date")

#: An outcome the officer is required to write down, so a completed visit says something.
MIN_OUTCOME_LENGTH = 10


def _lock(model, **kwargs):
    qs = model.objects.filter(**kwargs)
    if connection.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs


def _unknown_fields(fields, allowed):
    unknown = sorted(set(fields) - set(allowed))
    if unknown:
        raise ValidationError({
            "fields": f"Not settable here: {', '.join(unknown)}. "
                      f"Allowed: {', '.join(allowed)}."
        })


def _raise_if(problems):
    if problems:
        raise ValidationError(problems)


def _text(value):
    return (value or "").strip()


def _save_fields(*names):
    """update_fields without duplicates, which a partial PATCH can easily produce."""
    return list(dict.fromkeys([*names, "updated_at"]))


def resolve_village(village, farm, farmer):
    """The officer's words, else the farm's village/location, else the farmer's profile.

    Empty after all three means there is nothing real to say about the place, so the
    caller has to name it - AgriSathi does not invent a village.
    """
    given = _text(village)
    if given:
        return given[:200]
    if farm is not None:
        from_farm = _text(farm.village) or _text(farm.location)
        if from_farm:
            return from_farm[:200]
    profile = FarmerProfile.objects.filter(user=farmer).first()
    from_profile = _text(profile.location) if profile else ""
    if from_profile:
        return from_profile[:200]
    raise ValidationError({
        "village": "Say which village this visit is in - neither the farm nor the farmer's "
                   "profile has a location on file."
    })


# ----------------------------------------------------------------- visits

@transaction.atomic
def create_visit(*, officer, farmer, purpose, scheduled_date, slot=FieldVisit.Slot.MORNING,
                 farm=None, village="", description=""):
    """Book a visit for an approved farmer and tell that farmer an officer is coming."""
    _raise_if(visit_problems(officer=officer, farmer=farmer, farm=farm,
                             scheduled_date=scheduled_date, is_new=True))
    place = resolve_village(village, farm, farmer)
    visit = FieldVisit.objects.create(
        officer=officer, farmer=farmer, farm=farm, village=place, purpose=_text(purpose),
        description=description or "", scheduled_date=scheduled_date, slot=slot,
        status=FieldVisit.Status.SCHEDULED,
    )
    notify(
        farmer,
        title=f"Field visit booked for {visit.scheduled_date}",
        message=(f"{officer.username} scheduled a field visit on "
                 f"{visit.scheduled_date} ({visit.get_slot_display().lower()}) at "
                 f"{visit.village}{' - ' + visit.purpose if visit.purpose else ''}. "
                 f"Cancel it from your field visits page if the day does not work."),
        category="task", link=VISIT_LINK,
    )
    return visit


@transaction.atomic
def update_visit(visit_id, actor, **fields):
    """Re-book a still-scheduled visit; the row's farmer, farm and officer do not move."""
    _unknown_fields(fields, VISIT_EDITABLE)
    visit = _lock(FieldVisit, pk=visit_id).select_related("officer", "farmer", "farm").first()
    if visit is None:
        raise ValidationError({"visit": "Field visit not found."})
    assert_visit_writable(visit, actor, "reschedule")
    if visit.status != FieldVisit.Status.SCHEDULED:
        raise ValidationError({
            "status": (f"A {visit.get_status_display().lower()} visit cannot be edited - "
                       f"only a scheduled one. Cancel it and book another.")
        })
    for name, value in fields.items():
        setattr(visit, name, value)
    if "village" in fields or "farm" in fields or "farmer" in fields:
        visit.village = resolve_village(visit.village, visit.farm, visit.farmer)
    _raise_if(visit_problems(officer=visit.officer, farmer=visit.farmer, farm=visit.farm,
                             scheduled_date=visit.scheduled_date))
    visit.save(update_fields=_save_fields(*fields.keys(), "village"))
    if fields:
        notify(
            visit.farmer,
            title=f"Field visit moved to {visit.scheduled_date}",
            message=(f"{actor.username} updated your visit on {visit.scheduled_date} "
                     f"({visit.get_slot_display().lower()}) at {visit.village}."),
            category="task", link=VISIT_LINK,
        )
    return visit


def assert_visit_writable(visit, actor, action):
    """Start / complete / re-book: the assigned officer, or an administrator."""
    if is_platform_admin(actor) or actor.pk == visit.officer_id:
        return visit
    raise PermissionDenied(
        f"Only {visit.officer.username}, the officer booked on this visit, or an AgriSathi "
        f"administrator can {action} it."
    )


def assert_visit_cancellable(visit, actor):
    """The officer, the farmer the visit is for, or an administrator."""
    if (is_platform_admin(actor) or actor.pk == visit.officer_id
            or actor.pk == visit.farmer_id):
        return visit
    raise PermissionDenied(
        "Only the officer on this visit, the farmer it is booked for, or an AgriSathi "
        "administrator can cancel it."
    )


def _move_visit(visit_id, actor, to_status, *, cancel, note=""):
    visit = (_lock(FieldVisit, pk=visit_id)
             .select_related("officer", "farmer", "farm").first())
    if visit is None:
        raise ValidationError({"visit": "Field visit not found."})
    if cancel:
        assert_visit_cancellable(visit, actor)
    else:
        assert_visit_writable(visit, actor, "change this visit's status")

    if to_status not in VISIT_TRANSITIONS[visit.status]:
        raise ValidationError({
            "status": (f"Cannot move this visit from '{visit.status}' to '{to_status}'. "
                       f"A visit goes scheduled -> in progress -> completed, and either of "
                       f"the first two can be cancelled.")
        })

    visit.status = to_status
    changed = ["status", "updated_at"]
    if to_status == FieldVisit.Status.COMPLETED:
        visit.completed_at = timezone.now()
        visit.outcome = _text(note)
        changed += ["completed_at", "outcome"]
    if to_status == FieldVisit.Status.CANCELLED:
        visit.outcome = (f"Cancelled by {actor.username}"
                         + (f": {_text(note)}" if _text(note) else ""))
        changed.append("outcome")
    visit.save(update_fields=changed)

    # The actor tells the other side of the row; an administrator's decision is reported to
    # whichever party did not make it, so nobody learns about their own visit twice.
    for party in (visit.officer, visit.farmer):
        if party.pk == actor.pk:
            continue
        notify(
            party,
            title=f"Field visit {to_status.replace('_', ' ')}",
            message=(f"{actor.username} moved your visit on {visit.scheduled_date} at "
                     f"{visit.village} to {visit.get_status_display().lower()}."
                     + (f" Note: {visit.outcome}" if visit.outcome else "")),
            category="task", link=VISIT_LINK,
        )
    return visit


@transaction.atomic
def start_visit(visit_id, actor):
    """scheduled -> in_progress, stamped by the officer standing in the field."""
    return _move_visit(visit_id, actor, FieldVisit.Status.IN_PROGRESS, cancel=False)


@transaction.atomic
def complete_visit(visit_id, actor, note=""):
    """in_progress -> completed. The outcome is mandatory: a visit that says nothing happened
    is not a record an officer or a farmer can act on."""
    outcome = _text(note)
    if len(outcome) < MIN_OUTCOME_LENGTH:
        raise ValidationError({
            "note": (f"Write what the visit achieved - at least "
                     f"{MIN_OUTCOME_LENGTH} characters.")
        })
    return _move_visit(visit_id, actor, FieldVisit.Status.COMPLETED, cancel=False,
                       note=outcome)


@transaction.atomic
def cancel_visit(visit_id, actor, note=""):
    """scheduled or in_progress -> cancelled, with whoever gave a reason recorded."""
    return _move_visit(visit_id, actor, FieldVisit.Status.CANCELLED, cancel=True, note=note)


# ----------------------------------------------------------------- observations

def _farm_or_404(farm_id, field="farm"):
    if farm_id is None:
        return None
    if isinstance(farm_id, Farm):
        return farm_id
    farm = Farm.objects.filter(pk=farm_id).first()
    if farm is None:
        raise ValidationError({field: "No farm with that id."})
    return farm


@transaction.atomic
def create_observation(*, recorded_by, farm, crop, observation_type, severity, notes="",
                       observed_on=None, visit=None, follow_up_required=False):
    """Record what the officer saw, and tell the farm's owner what was found on their land."""
    farm = _farm_or_404(farm, "farm")
    observed_on = observed_on or timezone.localdate()
    if observed_on > timezone.localdate():
        raise ValidationError({"observed_on": "An observation is about something already "
                                             "seen - choose today or an earlier date."})
    _raise_if(observation_problems(visit=visit, farm=farm))
    observation = CropObservation.objects.create(
        visit=visit, farm=farm, recorded_by=recorded_by, crop=_text(crop),
        observation_type=observation_type, severity=severity, notes=notes or "",
        observed_on=observed_on, follow_up_required=bool(follow_up_required),
    )
    notify(
        farm.owner,
        title=f"{observation.get_severity_display()}-severity {observation.get_observation_type_display()}"
              f" noted on {observation.crop}",
        message=(f"{recorded_by.username} recorded a {observation.severity}-severity "
                 f"{observation.observation_type} observation on {observation.crop} at "
                 f"{farm.name} ({observation.observed_on})."
                 + (" An officer flagged that it needs follow-up."
                    if observation.follow_up_required else "")),
        category="task" if observation.follow_up_required else "general",
        link=OBSERVATION_LINK,
    )
    return observation


@transaction.atomic
def update_observation(observation_id, actor, **fields):
    """The recorder, or an administrator, corrects a reading. `farm` never moves - an
    observation about another farm belongs to another farmer."""
    _unknown_fields(fields, OBSERVATION_EDITABLE)
    observation = (_lock(CropObservation, pk=observation_id)
                   .select_related("farm", "farm__owner", "recorded_by", "visit").first())
    if observation is None:
        raise ValidationError({"observation": "Crop observation not found."})
    assert_observation_writable(observation, actor, "edit")
    for name, value in fields.items():
        setattr(observation, name, value)
    _raise_if(observation_problems(visit=observation.visit, farm=observation.farm))
    observation.save(update_fields=[*fields.keys(), "updated_at"])
    return observation


def assert_observation_writable(observation, actor, action):
    if is_platform_admin(actor) or actor.pk == observation.recorded_by_id:
        return observation
    raise PermissionDenied(
        f"Only {observation.recorded_by.username}, who recorded this observation, or an "
        f"AgriSathi administrator can {action} it."
    )


@transaction.atomic
def delete_observation(observation_id, actor):
    observation = (_lock(CropObservation, pk=observation_id)
                   .select_related("farm", "recorded_by").first())
    if observation is None:
        raise ValidationError({"observation": "Crop observation not found."})
    assert_observation_writable(observation, actor, "delete")
    label = f"{observation.get_observation_type_display()} on {observation.crop}"
    farm = observation.farm
    observation.delete()
    notify(farm.owner, title="An observation was withdrawn",
           message=(f"{actor.username} removed the {label} observation recorded on "
                    f"{farm.name} ({observation.observed_on})."),
           category="general", link=OBSERVATION_LINK)


# ----------------------------------------------------------------- follow-ups

@transaction.atomic
def create_follow_up(*, creator, title, farmer, due_date, description="", farm=None,
                     observation=None, assigned_to=None):
    """Owe a task to a farmer, by default on the officer who raised it."""
    farm = _farm_or_404(farm, "farm")
    assigned_to = assigned_to if assigned_to is not None else creator
    _raise_if(follow_up_problems(farmer=farmer, farm=farm, observation=observation))
    task = FollowUpTask.objects.create(
        title=_text(title), description=description or "", farmer=farmer, farm=farm,
        observation=observation, assigned_to=assigned_to, due_date=due_date,
        status=FollowUpTask.Status.OPEN,
    )
    parties = [farmer] + ([assigned_to] if assigned_to and assigned_to.pk != farmer.pk else [])
    for party in parties:
        if party.pk == creator.pk:
            continue
        notify(
            party,
            title=f"Follow-up due {task.due_date}",
            message=(f"{creator.username} raised '{task.title}'"
                     + (f" on {farm.name}" if farm is not None else "")
                     + f", due {task.due_date}. "
                     + ("It is on you to do it." if party.pk == task.assigned_to_id else
                        "An officer owes you this.")),
            category="task", link=FOLLOW_UP_LINK,
        )
    return task


@transaction.atomic
def update_follow_up(task_id, actor, **fields):
    """Change the wording, the date, the farm or who does it - never the status."""
    _unknown_fields(fields, FOLLOW_UP_EDITABLE)
    task = (_lock(FollowUpTask, pk=task_id)
            .select_related("farmer", "farm", "observation", "assigned_to").first())
    if task is None:
        raise ValidationError({"follow_up": "Follow-up task not found."})
    assert_follow_up_movable(task, actor, "update")
    if task.status not in FOLLOW_UP_UNRESOLVED_STATUSES:
        raise ValidationError({
            "status": (f"A {task.get_status_display().lower()} follow-up cannot be edited - "
                       f"raise a new one if the work came back.")
        })
    for name, value in fields.items():
        setattr(task, name, value)
    _raise_if(follow_up_problems(farmer=task.farmer, farm=task.farm,
                                 observation=task.observation))
    task.save(update_fields=[*fields.keys(), "updated_at"])
    return task


def assert_follow_up_movable(task, actor, action):
    """Start / complete: whoever the task is assigned to, or an administrator."""
    if is_platform_admin(actor) or (task.assigned_to_id and actor.pk == task.assigned_to_id):
        return task
    raise PermissionDenied(
        (f"Only {task.assigned_to.username}, the officer this follow-up is assigned to, or "
         f"an AgriSathi administrator can {action} it.")
        if task.assigned_to_id else
        "This follow-up has no assignee, so only an AgriSathi administrator can "
        f"{action} it."
    )


def assert_follow_up_cancellable(task, actor):
    if (is_platform_admin(actor) or actor.pk == task.farmer_id
            or (task.assigned_to_id and actor.pk == task.assigned_to_id)):
        return task
    raise PermissionDenied(
        "Only the officer this follow-up is assigned to, the farmer it is owed to, or an "
        "AgriSathi administrator can cancel it."
    )


def _move_follow_up(task_id, actor, to_status, *, cancel, note=""):
    task = (_lock(FollowUpTask, pk=task_id)
            .select_related("farmer", "assigned_to", "farm").first())
    if task is None:
        raise ValidationError({"follow_up": "Follow-up task not found."})
    if cancel:
        assert_follow_up_cancellable(task, actor)
    else:
        assert_follow_up_movable(task, actor, "change this follow-up's status")

    if to_status not in FOLLOW_UP_TRANSITIONS[task.status]:
        raise ValidationError({
            "status": (f"Cannot move this follow-up from '{task.status}' to '{to_status}'. "
                       f"A follow-up goes open -> in progress -> done, and either of the "
                       f"first two can be cancelled.")
        })

    task.status = to_status
    changed = ["status", "updated_at"]
    if to_status == FollowUpTask.Status.DONE:
        task.completed_at = timezone.now()
        changed.append("completed_at")
    if to_status == FollowUpTask.Status.CANCELLED:
        task.cancellation_note = _text(note)
        changed.append("cancellation_note")
    task.save(update_fields=changed)

    for party in filter(None, (task.assigned_to, task.farmer)):
        if party.pk == actor.pk:
            continue
        notify(
            party,
            title=f"Follow-up {to_status.replace('_', ' ')}: {task.title}",
            message=(f"{actor.username} marked '{task.title}' (due {task.due_date}) as "
                     f"{task.get_status_display().lower()}."
                     + (f" Reason: {task.cancellation_note}"
                        if task.cancellation_note else "")),
            category="task", link=FOLLOW_UP_LINK,
        )
    return task


@transaction.atomic
def start_follow_up(task_id, actor):
    return _move_follow_up(task_id, actor, FollowUpTask.Status.IN_PROGRESS, cancel=False)


@transaction.atomic
def complete_follow_up(task_id, actor):
    return _move_follow_up(task_id, actor, FollowUpTask.Status.DONE, cancel=False)


@transaction.atomic
def cancel_follow_up(task_id, actor, note=""):
    return _move_follow_up(task_id, actor, FollowUpTask.Status.CANCELLED, cancel=True,
                           note=note)


# ----------------------------------------------------------------- permission reads
# The serializers answer `can_*` from these, so the button a farmer sees is decided by the
# same predicate the endpoint enforces rather than by a second copy of the rule.

def can_progress_visit(visit, user):
    """May this account start or complete this visit right now?"""
    return (visit.status in VISIT_OPEN_STATUSES
            and (is_platform_admin(user) or user.pk == visit.officer_id))


def can_cancel_visit(visit, user):
    return (visit.status in VISIT_OPEN_STATUSES
            and (is_platform_admin(user) or user.pk in (visit.officer_id, visit.farmer_id)))


def can_manage_visit(visit, user):
    return can_progress_visit(visit, user) or can_cancel_visit(visit, user)


def can_manage_observation(observation, user):
    """Only the recorder, or an administrator, may correct or withdraw a reading."""
    return is_platform_admin(user) or user.pk == observation.recorded_by_id


def can_progress_follow_up(task, user):
    return (task.status in FOLLOW_UP_UNRESOLVED_STATUSES
            and (is_platform_admin(user)
                 or (task.assigned_to_id and user.pk == task.assigned_to_id)))


def can_cancel_follow_up(task, user):
    return (task.status in [FollowUpTask.Status.OPEN, FollowUpTask.Status.IN_PROGRESS]
            and (is_platform_admin(user) or user.pk == task.farmer_id
                 or (task.assigned_to_id and user.pk == task.assigned_to_id)))


def can_manage_follow_up(task, user):
    return can_progress_follow_up(task, user) or can_cancel_follow_up(task, user)
