"""Serializers for the support queue.

Field lists are the ones the frontend reads, and everything the service owns - the code,
the status, who is assigned, the response/resolution/closure timestamps - is read-only
here, so a request body cannot decide any of it. Internal notes are filtered by queryset
in `support/views.py`; this module keeps `is_internal` unwritable for anybody outside the
queue, so a requester cannot even file one by hand.
"""
from rest_framework import serializers

from accounts.models import Role
from accounts.services import workspace_for
from support import services
from support.models import Ticket, TicketMessage

#: The shortest description that saves a queue agent from a second round of questions.
MIN_DESCRIPTION_CHARS = 20


def role_label(user):
    """The workspace label the account actually opens - what the agent is called in the thread."""
    if user is None:
        return None
    return Role(workspace_for(user)).label


class TicketMessageSerializer(serializers.ModelSerializer):
    """One thread entry. `is_internal` is a staff-only claim, checked against the actor."""

    author_name = serializers.SerializerMethodField()
    author_role = serializers.SerializerMethodField()
    body = serializers.CharField(min_length=2)

    class Meta:
        model = TicketMessage
        fields = ["id", "ticket", "author", "author_name", "author_role", "is_internal",
                  "body", "created_at"]
        read_only_fields = ["id", "ticket", "author", "author_name", "author_role",
                            "created_at"]

    def get_author_name(self, obj):
        return obj.author.username

    def get_author_role(self, obj):
        return role_label(obj.author)

    def validate_is_internal(self, value):
        if value and not services.is_staff_actor(self.context["request"].user):
            raise serializers.ValidationError(
                "Internal notes are for the support queue. Ask the agent handling this "
                "ticket to write one."
            )
        return value


class TicketSerializer(serializers.ModelSerializer):
    """A ticket as both sides see it: same fields, different rows in the queryset.

    `message_count` counts only the messages the caller is allowed to read, so a staff
    note cannot show up as a message the requester cannot find.
    """

    category_display = serializers.CharField(source="get_category_display", read_only=True)
    channel_display = serializers.CharField(source="get_channel_display", read_only=True)
    priority_display = serializers.CharField(source="get_priority_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    requester_name = serializers.SerializerMethodField()
    requester_role = serializers.SerializerMethodField()
    assignee_name = serializers.SerializerMethodField()
    farm_name = serializers.SerializerMethodField()
    message_count = serializers.SerializerMethodField()
    resolution_hours = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()
    can_moderate = serializers.SerializerMethodField()
    description = serializers.CharField()

    class Meta:
        model = Ticket
        fields = [
            "id", "code", "title", "description", "category", "category_display",
            "channel", "channel_display", "priority", "priority_display", "status",
            "status_display", "requester", "requester_name", "requester_role", "assignee",
            "assignee_name", "reference", "farm", "farm_name", "message_count",
            "first_response_at", "resolved_at", "closed_at", "resolution", "created_at",
            "updated_at", "resolution_hours", "is_mine", "can_moderate",
        ]
        # `code` has a model default, which DRF would otherwise treat as a writable
        # optional field; a client must never supply or replace it.
        read_only_fields = [
            "id", "code", "status", "status_display", "requester", "requester_name",
            "requester_role", "assignee", "assignee_name", "farm_name", "message_count",
            "first_response_at", "resolved_at", "closed_at", "resolution", "created_at",
            "updated_at", "resolution_hours", "is_mine", "can_moderate",
        ]

    def _actor(self):
        request = self.context.get("request")
        return getattr(request, "user", None) if request else None

    def get_requester_name(self, obj):
        return obj.requester.username

    def get_requester_role(self, obj):
        return role_label(obj.requester)

    def get_assignee_name(self, obj):
        return obj.assignee.username if obj.assignee else None

    def get_farm_name(self, obj):
        return obj.farm.name if obj.farm else None

    def get_message_count(self, obj):
        count = getattr(obj, "_message_count", None)
        if count is not None:
            return count
        actor = self._actor()
        if services.is_staff_actor(actor):
            return obj.messages.count()
        return obj.messages.filter(is_internal=False).count()

    def get_resolution_hours(self, obj):
        return None if obj.resolution_hours is None else float(obj.resolution_hours)

    def get_is_mine(self, obj):
        actor = self._actor()
        return bool(actor and actor.pk == obj.requester_id)

    def get_can_moderate(self, obj):
        return services.is_staff_actor(self._actor())

    def validate_description(self, value):
        if len((value or "").strip()) < MIN_DESCRIPTION_CHARS:
            raise serializers.ValidationError(
                f"Describe the problem in at least {MIN_DESCRIPTION_CHARS} characters - "
                f"say what you expected, what happened, and when."
            )
        return value

    def validate_priority(self, value):
        actor = self._actor()
        if value == Ticket.Priority.URGENT and not services.is_staff_actor(actor):
            raise serializers.ValidationError(
                "Only support staff can mark a ticket urgent. Raise it as high and the "
                "queue will triage it."
            )
        return value

    def validate_farm(self, value):
        if value is not None:
            actor = self._actor()
            if actor is None or value.owner_id != actor.pk:
                raise serializers.ValidationError("Link one of your own farms.")
        return value
