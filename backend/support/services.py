"""Ticket creation and the support status machine.

Two rules shape this module.

1. Django decides, not React. `is_staff_actor` is the single test for "may work the queue":
   every staff-only move goes through it, every move is checked against `TRANSITIONS` on a
   locked row, and `is_internal` is derived from the actor's own grants - never from the
   request body that asked for it.
2. Nothing is invented. `code` is minted here, `first_response_at` / `resolved_at` /
   `closed_at` are stamped from the clock at the moment the move happens, and a
   notification goes only to a real counterparty: a reply on a ticket nobody is working
   notifies nobody instead of guessing who should have seen it.

SQLite has no row locks in production, but `_lock` below is the project's
`select_for_update` pattern (see `logistics/services.py`), so the same code is safe on a
backend that does.
"""
from django.contrib.auth.models import User
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import Role
from accounts.services import has_role, is_platform_admin
from notifications.services import notify
from support.models import Ticket, TicketMessage

#: The page the notification opens.
SUPPORT_LINK = "/support/tickets"

#: The only legal graph. `resolve` is reachable from `in_progress` alone, so picking a
#: ticket up (or answering it) always happens before it can be ended.
TRANSITIONS = {
    Ticket.Status.OPEN: {Ticket.Status.IN_PROGRESS},
    Ticket.Status.IN_PROGRESS: {Ticket.Status.PENDING_USER, Ticket.Status.RESOLVED},
    Ticket.Status.PENDING_USER: {Ticket.Status.IN_PROGRESS},
    Ticket.Status.RESOLVED: {Ticket.Status.CLOSED, Ticket.Status.OPEN},
    Ticket.Status.CLOSED: {Ticket.Status.OPEN},
}

#: Anything the queue still owns - resolved and closed tickets are out of these lists.
OPEN_STATUSES = [Ticket.Status.OPEN, Ticket.Status.IN_PROGRESS, Ticket.Status.PENDING_USER]

#: A person outside the Support workspace may raise `low`, `normal` or `high`. `urgent` is
#: the call that pulls somebody off the queue, so only staff may make it.
REQUESTER_PRIORITIES = [Ticket.Priority.LOW, Ticket.Priority.NORMAL, Ticket.Priority.HIGH]

#: Notifications that ask the recipient for work, versus notices that only inform them.
ACTION_CATEGORY = "task"
NOTICE_CATEGORY = "general"


def is_staff_actor(user):
    """Support staff with an approved grant, or an AgriSathi administrator."""
    if not getattr(user, "pk", None):
        return False
    return is_platform_admin(user) or has_role(user, Role.SUPPORT)


def _lock(model, **kwargs):
    qs = model.objects.filter(**kwargs)
    if connection.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs


def _ticket(ticket_id):
    ticket = (_lock(Ticket, pk=ticket_id)
              .select_related("requester", "assignee").first())
    if ticket is None:
        raise ValidationError({"ticket": "No ticket with that id."})
    return ticket


def assert_moderator(actor, action):
    """The queue-side check: assign, answer, resolve, close and hold are staff-only."""
    if not is_staff_actor(actor):
        raise PermissionDenied(
            f"Only AgriSathi support staff or an administrator can {action}."
        )


def _apply(ticket, target):
    if target not in TRANSITIONS[ticket.status]:
        raise ValidationError({
            "status": f"Cannot move this ticket from '{ticket.status}' to '{target}'."
        })
    ticket.status = target


def _add_message(ticket, actor, body, *, internal=False):
    """One append-only thread entry; the author is always the authenticated actor."""
    text = (body or "").strip()
    if len(text) < 2:
        raise ValidationError({"body": "Write at least two characters."})
    return TicketMessage.objects.create(ticket=ticket, author=actor, body=text,
                                        is_internal=bool(internal))


def _counterparty(ticket, actor):
    """The other side of this row.

    Staff tell the requester; a requester tells whoever is working the ticket. An
    unassigned ticket has no second party yet, so the caller notifies nobody.
    """
    if ticket.requester_id == getattr(actor, "pk", None):
        return ticket.assignee
    return ticket.requester


def _tell_other_side(ticket, actor, *, title, message, category=ACTION_CATEGORY):
    target = _counterparty(ticket, actor)
    if target is not None and target.pk != getattr(actor, "pk", None):
        notify(target, title=title, message=message, category=category, link=SUPPORT_LINK)
    return ticket


def _thread_line(actor, ticket):
    return (f"{actor.username} wrote on '{ticket.title}' ({ticket.code}):")


# ---------------------------------------------------------------- creation


@transaction.atomic
def create_ticket(*, requester, title, description, category=Ticket.Category.GENERAL,
                  channel=Ticket.Channel.WEB, priority=Ticket.Priority.NORMAL,
                  reference="", farm=None):
    """Mint the ticket: server-generated code, status `open`, requester from the session."""
    clean_title = (title or "").strip()
    clean_description = (description or "").strip()
    if not clean_title:
        raise ValidationError({"title": "Say what the problem is in one line."})
    if not clean_description:
        raise ValidationError({"description": "Describe the problem before sending it."})
    if priority not in REQUESTER_PRIORITIES and not is_staff_actor(requester):
        raise ValidationError({"priority": "Only support staff can mark a ticket urgent."})
    if farm is not None and farm.owner_id != requester.pk:
        raise ValidationError({"farm": "Link one of your own farms."})

    ticket = Ticket.objects.create(
        requester=requester, title=clean_title, description=clean_description,
        category=category, channel=channel, priority=priority, status=Ticket.Status.OPEN,
        reference=(reference or "").strip(), farm=farm,
    )
    # Nothing is notified on creation: there is no assignee yet, and the requester knows
    # they raised the ticket. Notifying the whole queue would invent recipients.
    return ticket


# ---------------------------------------------------------------- queue moves


@transaction.atomic
def assign_ticket(*, ticket_id, actor, assignee_id):
    """Hand the ticket to the account that will work it."""
    ticket = _ticket(ticket_id)
    assert_moderator(actor, "assign tickets")
    # A missing or non-numeric id is a bad request, not a crash inside the pk lookup.
    if not str(assignee_id or "").isdigit():
        raise ValidationError({"assignee": "Pick an AgriSathi account by its id."})
    assignee = User.objects.filter(pk=assignee_id).first()
    if assignee is None:
        raise ValidationError({"assignee": "No AgriSathi account with that id."})

    ticket.assignee = assignee
    # Picking a ticket out of the unassigned pile is the first piece of work on it.
    if ticket.status == Ticket.Status.OPEN:
        _apply(ticket, Ticket.Status.IN_PROGRESS)
    ticket.save(update_fields=["assignee", "status", "updated_at"])

    if assignee.pk != actor.pk:
        notify(assignee, title=f"{ticket.code} is now yours",
               message=f"{actor.username} assigned you '{ticket.title}', raised by "
                       f"{ticket.requester.username}. Answer it from the support queue.",
               category=ACTION_CATEGORY, link=SUPPORT_LINK)
    return _tell_other_side(ticket, actor, title=f"{ticket.code} has been assigned",
                            message=f"{actor.username} assigned '{ticket.title}' to "
                                    f"{assignee.username}.")


@transaction.atomic
def respond(*, ticket_id, actor, body, internal=False):
    """The reply button, for both sides.

    Staff move the ticket to `in_progress` and the first answer the requester can actually
    read stamps `first_response_at`; a requester's reply brings a ticket held for them back
    into work. An internal note changes nothing for the requester, so it is not a response
    and does not stamp the clock.
    """
    ticket = _ticket(ticket_id)
    if ticket.is_resolved_or_closed:
        raise ValidationError({
            "status": f"This ticket is '{ticket.status}'. Reopen it before adding to the "
                      f"thread."
        })
    staff = is_staff_actor(actor)
    internal = bool(internal) and staff
    _add_message(ticket, actor, body, internal=internal)

    if ticket.status != Ticket.Status.IN_PROGRESS:
        _apply(ticket, Ticket.Status.IN_PROGRESS)
    if staff and not internal and ticket.first_response_at is None:
        ticket.first_response_at = timezone.now()
    ticket.save(update_fields=["status", "first_response_at", "updated_at"])

    if internal:
        return ticket
    return _tell_other_side(
        ticket, actor,
        title=f"New reply on {ticket.code}",
        message=f"{_thread_line(actor, ticket)} {body.strip()[:200]}",
    )


@transaction.atomic
def post_message(*, ticket_id, actor, body, internal=False):
    """Add to the thread without moving the status - `respond` is what does that."""
    ticket = _ticket(ticket_id)
    if ticket.is_resolved_or_closed and ticket.requester_id == actor.pk:
        raise ValidationError({
            "status": f"This ticket is '{ticket.status}'. Reopen it before replying."
        })
    internal = bool(internal) and is_staff_actor(actor)
    message = _add_message(ticket, actor, body, internal=internal)
    if not internal:
        _tell_other_side(ticket, actor, title=f"New reply on {ticket.code}",
                         message=f"{_thread_line(actor, ticket)} {body.strip()[:200]}")
    return message


@transaction.atomic
def mark_waiting(*, ticket_id, actor, note=""):
    """`in_progress -> pending_user`: the ball is with the requester, and the thread says why."""
    ticket = _ticket(ticket_id)
    assert_moderator(actor, "put a ticket back to the requester")
    _apply(ticket, Ticket.Status.PENDING_USER)
    ticket.save(update_fields=["status", "updated_at"])
    text = (note or "").strip()
    if text:
        _add_message(ticket, actor, text)
    return _tell_other_side(
        ticket, actor, title=f"{ticket.code} needs something from you",
        message=f"{_thread_line(actor, ticket)} {text or 'Please read the thread and reply.'}",
    )


@transaction.atomic
def resolve_ticket(*, ticket_id, actor, resolution):
    """`in_progress -> resolved`, and only with the words saying how it was fixed."""
    ticket = _ticket(ticket_id)
    assert_moderator(actor, "resolve tickets")
    text = (resolution or "").strip()
    if not text:
        raise ValidationError({
            "resolution": "Describe how this was resolved before resolving the ticket."
        })
    _apply(ticket, Ticket.Status.RESOLVED)
    ticket.resolved_at = timezone.now()
    ticket.resolution = text
    ticket.save(update_fields=["status", "resolved_at", "resolution", "updated_at"])
    return _tell_other_side(
        ticket, actor, title=f"{ticket.code} is resolved",
        message=f"{_thread_line(actor, ticket)} {text[:200]}",
        category=NOTICE_CATEGORY,
    )


@transaction.atomic
def close_ticket(*, ticket_id, actor, note=""):
    """`resolved -> closed`: the administrative end of a thread somebody already resolved."""
    ticket = _ticket(ticket_id)
    assert_moderator(actor, "close tickets")
    _apply(ticket, Ticket.Status.CLOSED)
    ticket.closed_at = timezone.now()
    ticket.closing_note = (note or "").strip()
    ticket.save(update_fields=["status", "closed_at", "closing_note", "updated_at"])
    return _tell_other_side(
        ticket, actor, title=f"{ticket.code} is closed",
        message=f"Support closed '{ticket.title}' ({ticket.code})."
                + (f" Note: {ticket.closing_note[:200]}" if ticket.closing_note else ""),
        category=NOTICE_CATEGORY,
    )


@transaction.atomic
def reopen_ticket(*, ticket_id, actor, note=""):
    """`resolved|closed -> open`, by the requester who is still stuck or by staff.

    `resolved_at` and `closed_at` are cleared: a ticket that is back in the queue has not
    been resolved, and must stop counting towards `avg_resolution_hours`. The resolution
    text stays as the record of what support already tried.
    """
    ticket = _ticket(ticket_id)
    if not (ticket.requester_id == actor.pk or is_staff_actor(actor)):
        raise PermissionDenied(
            "Only the requester, or AgriSathi support staff, can reopen this ticket."
        )
    _apply(ticket, Ticket.Status.OPEN)
    ticket.resolved_at = None
    ticket.closed_at = None
    ticket.save(update_fields=["status", "resolved_at", "closed_at", "updated_at"])
    text = (note or "").strip()
    if text:
        # The reason belongs in the thread both sides read, not in a column nobody sees.
        _add_message(ticket, actor, text)
    return _tell_other_side(
        ticket, actor, title=f"{ticket.code} was reopened",
        message=f"'{ticket.title}' ({ticket.code}) is back in the support queue"
                + (f": {text[:200]}" if text else "."),
    )
