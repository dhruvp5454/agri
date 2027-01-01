from accounts.models import Role
from accounts.services import has_role
from django.utils import timezone
from rest_framework import serializers

from consultations.models import (
    STATUS_NOTE,
    ConsultationRequest,
    ExpertAvailability,
    ExpertProfile,
)
from consultations.services import allowed_next_statuses, can_transition

ALLOWED_ATTACHMENT_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024


class ExpertAvailabilitySerializer(serializers.ModelSerializer):
    weekday_display = serializers.CharField(source="get_weekday_display", read_only=True)

    class Meta:
        model = ExpertAvailability
        fields = ["id", "weekday", "weekday_display", "start_time", "end_time",
                  "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        start = attrs.get("start_time", getattr(self.instance, "start_time", None))
        end = attrs.get("end_time", getattr(self.instance, "end_time", None))
        if start and end and start >= end:
            raise serializers.ValidationError(
                {"end_time": "The window must end after it starts."}
            )
        weekday = attrs.get("weekday", getattr(self.instance, "weekday", None))
        expert = self.instance.expert if self.instance else self.context["request"].user
        clashes = ExpertAvailability.objects.filter(
            expert=expert, weekday=weekday, is_active=True
        )
        if self.instance:
            clashes = clashes.exclude(pk=self.instance.pk)
        for window in clashes:
            if start < window.end_time and end > window.start_time:
                raise serializers.ValidationError(
                    {
                        "start_time": (
                            f"This overlaps your existing window "
                            f"{window.start_time:%H:%M}-{window.end_time:%H:%M}."
                        )
                    }
                )
        return attrs


class ExpertProfileSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    username = serializers.CharField(source="user.username", read_only=True)
    display_name = serializers.SerializerMethodField()
    expertise_list = serializers.ListField(child=serializers.CharField(), read_only=True)
    open_request_count = serializers.IntegerField(read_only=True)
    has_capacity = serializers.BooleanField(read_only=True)
    availability = serializers.SerializerMethodField()

    class Meta:
        model = ExpertProfile
        fields = [
            "id", "user_id", "username", "display_name", "headline", "bio", "expertise",
            "expertise_list", "languages", "years_experience", "is_accepting_requests",
            "max_open_requests", "open_request_count", "has_capacity", "availability",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "user_id", "username", "created_at", "updated_at"]

    def get_display_name(self, obj):
        return obj.user.get_full_name() or obj.user.username

    def get_availability(self, obj):
        windows = obj.user.expert_availability.filter(is_active=True)
        return ExpertAvailabilitySerializer(windows, many=True).data


class ConsultationRequestSerializer(serializers.ModelSerializer):
    farmer = serializers.StringRelatedField(read_only=True)
    assigned_to = serializers.StringRelatedField(read_only=True)
    status_note = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    slot_display = serializers.CharField(source="get_slot_display", read_only=True)
    contact_preference_display = serializers.CharField(
        source="get_contact_preference_display", read_only=True
    )
    is_open = serializers.SerializerMethodField()
    attachment_name = serializers.SerializerMethodField()

    #: Only the review team or the assigned expert may move a request along.
    STAFF_ONLY_FIELDS = ["status", "assigned_expert", "expert_feedback"]

    class Meta:
        model = ConsultationRequest
        fields = [
            "id", "farmer", "topic", "description", "preferred_date", "slot", "slot_display",
            "contact_preference", "contact_preference_display", "status", "status_display",
            "status_note", "assigned_expert", "assigned_to", "farmer_notes", "attachment",
            "attachment_name", "expert_feedback", "is_open", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "farmer", "created_at", "updated_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not self._is_handler(user):
            for field in self.STAFF_ONLY_FIELDS:
                self.fields[field].read_only = True

    @staticmethod
    def _is_handler(user) -> bool:
        """Staff or a verified AgriSathi expert - both may write the review fields."""
        return bool(user and user.is_authenticated and (user.is_staff or has_role(user, Role.EXPERT)))

    def get_status_note(self, obj):
        return STATUS_NOTE

    def get_is_open(self, obj):
        return obj.is_open

    def get_attachment_name(self, obj):
        return obj.attachment.name.rsplit("/", 1)[-1] if obj.attachment else ""

    def validate_attachment(self, value):
        if value is None:
            return value
        name = value.name.lower()
        if not any(name.endswith(ext) for ext in ALLOWED_ATTACHMENT_EXTENSIONS):
            raise serializers.ValidationError(
                "Upload a JPG, PNG, WebP or PDF file."
            )
        if value.size > MAX_ATTACHMENT_BYTES:
            raise serializers.ValidationError(
                f"This file is {value.size / 1048576:.1f} MB. Attachments stay under 10 MB."
            )
        return value

    def validate_topic(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("Describe the topic in a few words.")
        return value

    def validate_description(self, value):
        value = (value or "").strip()
        if len(value) < 15:
            raise serializers.ValidationError(
                "Add the crop, area and what you have already tried - the team needs detail."
            )
        return value

    def validate_preferred_date(self, value):
        today = timezone.localdate()
        if value < today:
            raise serializers.ValidationError("Pick today or a future date.")
        if value > today.replace(year=today.year + 1):
            raise serializers.ValidationError("Preferred date is too far ahead.")
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        is_staff = self._is_handler(user)

        current = self.instance.status if self.instance else ConsultationRequest.Status.REQUESTED
        target = attrs.get("status")
        if target and target != current:
            if not is_staff:
                raise serializers.ValidationError(
                    {"status": "Only the AgriSathi review team can change this status."}
                )
            if not can_transition(current, target):
                raise serializers.ValidationError(
                    {
                        "status": (
                            f"Cannot move a request from '{current}' to '{target}'. "
                            f"Allowed next: {', '.join(allowed_next_statuses(current)) or 'none'}."
                        )
                    }
                )
        if self.instance is None and "preferred_date" not in attrs:
            raise serializers.ValidationError({"preferred_date": "Preferred date is required."})
        return attrs
