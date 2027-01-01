"""Support queue API.

Two access rules, both enforced on the server:

* queue visibility - an account outside the Support workspace lists only the tickets it
  raised, so somebody else's id is a 404 rather than a rendered row. A single ticket may
  additionally be opened by the account it is assigned to, because that is the party the
  queue is talking to; staff and administrators see the whole queue;
* internal notes - `is_internal` rows are dropped from the thread for anybody who is not
  in the queue, so a staff note never reaches a requester.

These views read the body, call `support/services.py` and re-serialize the row it returns.
Who-may-act and the status graph live there, so no endpoint can be reached around them.
"""
from django.db.models import Count, Q
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from support import services
from support.models import Ticket
from support.serializers import TicketMessageSerializer, TicketSerializer

STATUS_ORDERING = ["-updated_at"]


def _text(value):
    return (value or "").strip()


def _field(request, key):
    """One body key, tolerant of form data as well as JSON."""
    getter = getattr(request.data, "get", None)
    return getter(key) if callable(getter) else None


def _body(request, *keys):
    """The first body key the client filled in, so one action accepts `message` or `note`."""
    for key in keys:
        value = _field(request, key)
        if value is not None and _text(str(value)):
            return _text(str(value))
    return ""


def _flag(request, key):
    return str(_field(request, key) or "").strip().lower() in ("1", "true", "yes", "on")


def _multi(queryset, field, raw):
    """`?status=open,in_progress` - an unknown value simply matches no row, never a 500."""
    wanted = [part for part in (raw or "").split(",") if part]
    return queryset.filter(**{f"{field}__in": wanted}) if wanted else queryset


class TicketViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                    mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Farmers and buyers raise and read their own tickets; the queue reads all of them.

    Deliberately not a `ModelViewSet`: a requester cannot edit a description after filing
    it, decide the status, or assign anybody. Those move through the actions below, where
    the service re-checks the actor.
    """

    serializer_class = TicketSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        staff = services.is_staff_actor(user)

        if staff:
            qs = Ticket.objects.select_related("requester", "assignee", "farm").annotate(
                _message_count=Count("messages"))
        else:
            # A requester's count must match the messages they can actually open, so
            # internal notes are excluded in SQL, not hidden in the template.
            qs = (Ticket.objects.select_related("requester", "assignee", "farm")
                  .annotate(_message_count=Count(
                      "messages", filter=Q(messages__is_internal=False))))
            if self.action == "list":
                # The queue a farmer browses is only ever the tickets they raised.
                qs = qs.filter(requester=user)
            else:
                # One row may also be opened by the account it was assigned to, which is
                # why the detail actions gate on either party instead of the requester.
                qs = qs.filter(Q(requester=user) | Q(assignee=user))

        qs = _multi(qs, "status", params.get("status"))
        priority = _text(params.get("priority", ""))
        if priority:
            qs = qs.filter(priority=priority)
        category = _text(params.get("category", ""))
        if category:
            qs = qs.filter(category=category)
        if _text(params.get("mine", "")) in ("1", "true"):
            # On the queue page "mine" is what this agent is working; for a requester
            # every row already is theirs.
            if staff:
                qs = qs.filter(assignee=user)
        # Annotating can drop Meta ordering, so it is restated: a paged queue without a
        # stable order can skip a ticket between pages.
        return qs.order_by(*STATUS_ORDERING)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        ticket = services.create_ticket(
            requester=request.user,
            title=data["title"],
            description=data["description"],
            category=data.get("category", Ticket.Category.GENERAL),
            channel=data.get("channel", Ticket.Channel.WEB),
            priority=data.get("priority", Ticket.Priority.NORMAL),
            reference=data.get("reference", ""),
            farm=data.get("farm"),
        )
        return Response(self.get_serializer(ticket).data, status=201)

    def _run(self, request, func, **extra):
        ticket = func(ticket_id=self.get_object().pk, actor=request.user, **extra)
        return Response(self.get_serializer(ticket).data)

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        """`{"assignee": <userId>}` - staff move, and the ticket leaves the unassigned pile."""
        return self._run(request, services.assign_ticket,
                         assignee_id=_field(request, "assignee"))

    @action(detail=True, methods=["post"])
    def respond(self, request, pk=None):
        """`{"message": "...", "internal": false}` - the reply both sides can post."""
        return self._run(request, services.respond,
                         body=_body(request, "message", "body", "note"),
                         internal=_flag(request, "internal"))

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        """`{"resolution": "..."}` - required, and only for the queue."""
        return self._run(request, services.resolve_ticket,
                         resolution=_body(request, "resolution", "note"))

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        return self._run(request, services.close_ticket, note=_body(request, "note"))

    @action(detail=True, methods=["post"])
    def waiting(self, request, pk=None):
        """`in_progress -> pending_user` when the queue is owed something by the requester."""
        return self._run(request, services.mark_waiting, note=_body(request, "note", "message"))

    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        """The requester says it is still broken, or the queue reopens its own mistake."""
        return self._run(request, services.reopen_ticket, note=_body(request, "note", "message"))

    @action(detail=True, methods=["get", "post"], url_path="messages")
    def messages(self, request, pk=None):
        """The thread. `get_object()` already proved the caller is a party to this ticket."""
        ticket = self.get_object()
        queryset = (ticket.messages.select_related("author", "ticket")
                    .order_by("created_at", "id"))
        if not services.is_staff_actor(request.user):
            queryset = queryset.filter(is_internal=False)

        if request.method == "POST":
            serializer = TicketMessageSerializer(
                data=request.data, context=self.get_serializer_context())
            serializer.is_valid(raise_exception=True)
            message = services.post_message(
                ticket_id=ticket.pk, actor=request.user,
                body=serializer.validated_data["body"],
                internal=serializer.validated_data.get("is_internal", False),
            )
            return Response(TicketMessageSerializer(message).data, status=201)

        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(
                TicketMessageSerializer(page, many=True,
                                        context=self.get_serializer_context()).data)
        return Response(TicketMessageSerializer(queryset, many=True).data)
