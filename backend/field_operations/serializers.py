"""Serializers for the field officer workspace.

Two things are decided here rather than trusted from the client: who the officer on a new
visit is (the authenticated request user, never a body field), and whether the person
reading a row may act on it (`can_manage` / `can_progress` / `can_cancel`, computed from the
same predicates `field_operations/services.py` enforces on the write).

Row-level rules that both an API call and a Django admin form must obey live in
`field_operations/models.py`; these serializers add only the shape the frontend reads, so a
date or a severity the model rejects is still rejected here first with a field name on it.
"""
from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework import serializers

from farms.models import Farm
from field_operations import services
from field_operations.models import (CropObservation, FieldVisit, FollowUpTask,
                                     follow_up_problems, observation_problems)


def _user_of(serializer):
    """The account asking, for the `can_*` flags; absent in a bare serializer dump."""
    request = serializer.context.get("request")
    return getattr(request, "user", None)


def _unchanged_or_reject(attrs, instance, name, message):
    """Pop a writable relation the client merely repeated; refuse a genuine swap."""
    value = attrs.get(name)
    if instance is None or value is None:
        return attrs
    current = getattr(instance, name)
    if current is not None and value.pk == current.pk:
        attrs.pop(name)
        return attrs
    raise serializers.ValidationError({name: message})


class FieldVisitSerializer(serializers.ModelSerializer):
    """A booked visit. `farmer` and `farm` are chosen at booking and frozen afterwards."""

    officer = serializers.PrimaryKeyRelatedField(read_only=True)
    officer_name = serializers.CharField(source="officer.username", read_only=True)
    farmer = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    farmer_name = serializers.CharField(source="farmer.username", read_only=True)
    farm = serializers.PrimaryKeyRelatedField(queryset=Farm.objects.all(), required=False,
                                             allow_null=True)
    farm_name = serializers.SerializerMethodField()
    village = serializers.CharField(max_length=200, required=False, allow_blank=True)
    purpose = serializers.CharField(max_length=200, trim_whitespace=True)
    scheduled_date = serializers.DateField()
    slot = serializers.ChoiceField(choices=FieldVisit.Slot.choices, required=False)
    slot_display = serializers.CharField(source="get_slot_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    observation_count = serializers.SerializerMethodField()
    can_manage = serializers.SerializerMethodField()
    can_progress = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()

    class Meta:
        model = FieldVisit
        fields = [
            "id", "officer", "officer_name", "farmer", "farmer_name", "farm", "farm_name",
            "village", "purpose", "description", "scheduled_date", "slot", "slot_display",
            "status", "status_display", "outcome", "completed_at", "created_at",
            "observation_count", "can_manage", "can_progress", "can_cancel",
        ]
        read_only_fields = ["id", "officer", "officer_name", "farmer_name", "farm_name",
                            "slot_display", "status", "status_display", "outcome",
                            "completed_at", "created_at", "observation_count", "can_manage",
                            "can_progress", "can_cancel"]

    def validate_scheduled_date(self, value):
        """A visit is never booked into a date that has already gone."""
        if value < timezone.localdate():
            raise serializers.ValidationError("Choose today or a future date for the visit.")
        return value

    def validate(self, attrs):
        visit = self.instance
        if visit is not None and visit.status != FieldVisit.Status.SCHEDULED:
            raise serializers.ValidationError({
                "status": (f"A {visit.get_status_display().lower()} visit cannot be edited. "
                           f"Only a scheduled visit can be re-booked.")
            })
        _unchanged_or_reject(attrs, visit, "farmer",
                             "The farmer on a visit is fixed once it is booked; cancel this "
                             "visit and schedule another for the other farmer.")
        _unchanged_or_reject(attrs, visit, "farm",
                             "The farm on a visit is fixed once it is booked; cancel this "
                             "visit and schedule another on the other farm.")
        return attrs

    def create(self, validated_data):
        return services.create_visit(officer=_user_of(self), **validated_data)

    def update(self, instance, validated_data):
        return services.update_visit(instance.pk, _user_of(self), **validated_data)

    def get_farm_name(self, obj):
        """None when the farm row is gone - the visit still has its village."""
        return obj.farm.name if obj.farm_id else None

    def get_observation_count(self, obj):
        """Reads the SQL annotation when the viewset supplied one."""
        count = getattr(obj, "_observation_count", None)
        if count is None:
            count = obj.observations.count()
        return count

    def get_can_manage(self, obj):
        user = _user_of(self)
        return bool(user and user.is_authenticated and services.can_manage_visit(obj, user))

    def get_can_progress(self, obj):
        user = _user_of(self)
        return bool(user and user.is_authenticated and services.can_progress_visit(obj, user))

    def get_can_cancel(self, obj):
        user = _user_of(self)
        return bool(user and user.is_authenticated and services.can_cancel_visit(obj, user))


class CropObservationSerializer(serializers.ModelSerializer):
    """A reading taken on the ground. `farm` is fixed, so a row never crosses to another
    farmer's land; `recorded_by` is the officer making the call, not a client claim."""

    visit = serializers.PrimaryKeyRelatedField(queryset=FieldVisit.objects.all(),
                                               required=False, allow_null=True)
    visit_label = serializers.SerializerMethodField()
    farm = serializers.PrimaryKeyRelatedField(queryset=Farm.objects.all())
    farm_name = serializers.SerializerMethodField()
    crop = serializers.CharField(max_length=100, trim_whitespace=True)
    observation_type = serializers.ChoiceField(choices=CropObservation.ObservationType.choices)
    observation_type_display = serializers.CharField(source="get_observation_type_display",
                                                    read_only=True)
    severity = serializers.ChoiceField(choices=CropObservation.Severity.choices)
    severity_display = serializers.CharField(source="get_severity_display", read_only=True)
    observed_on = serializers.DateField(required=False)
    recorded_by = serializers.PrimaryKeyRelatedField(read_only=True)
    recorded_by_name = serializers.CharField(source="recorded_by.username", read_only=True)
    can_manage = serializers.SerializerMethodField()

    class Meta:
        model = CropObservation
        fields = [
            "id", "visit", "visit_label", "farm", "farm_name", "crop", "observation_type",
            "observation_type_display", "severity", "severity_display", "notes",
            "observed_on", "follow_up_required", "recorded_by", "recorded_by_name",
            "created_at", "can_manage",
        ]
        read_only_fields = ["id", "visit_label", "farm_name", "observation_type_display",
                            "severity_display", "recorded_by", "recorded_by_name",
                            "created_at", "can_manage"]

    def validate(self, attrs):
        observation = self.instance
        if observation is not None:
            _unchanged_or_reject(attrs, observation, "farm",
                                 "An observation stays on the farm it was recorded on; "
                                 "record a new one for the other farm.")
        observed_on = attrs.get("observed_on")
        if observed_on is not None and observed_on > timezone.localdate():
            raise serializers.ValidationError({
                "observed_on": "An observation is about something already seen - choose "
                               "today or an earlier date."
            })
        visit = attrs.get("visit")
        farm = attrs.get("farm") or getattr(observation, "farm", None)
        if visit is not None and farm is not None:
            problems = observation_problems(visit=visit, farm=farm)
            if problems:
                raise serializers.ValidationError(problems)
        return attrs

    def create(self, validated_data):
        return services.create_observation(recorded_by=_user_of(self), **validated_data)

    def update(self, instance, validated_data):
        return services.update_observation(instance.pk, _user_of(self), **validated_data)

    def get_visit_label(self, obj):
        if obj.visit_id is None:
            return None
        return f"Visit #{obj.visit.pk} - {obj.visit.village}, {obj.visit.scheduled_date}"

    def get_farm_name(self, obj):
        return obj.farm.name

    def get_can_manage(self, obj):
        user = _user_of(self)
        return bool(user and user.is_authenticated
                    and services.can_manage_observation(obj, user))


class FollowUpSerializer(serializers.ModelSerializer):
    """A task owed to a farmer. `farmer` is fixed at creation; `status` moves only through
    the start / complete / cancel endpoints."""

    farmer = serializers.PrimaryKeyRelatedField(queryset=User.objects.all())
    farmer_name = serializers.CharField(source="farmer.username", read_only=True)
    farm = serializers.PrimaryKeyRelatedField(queryset=Farm.objects.all(), required=False,
                                             allow_null=True)
    farm_name = serializers.SerializerMethodField()
    observation = serializers.PrimaryKeyRelatedField(queryset=CropObservation.objects.all(),
                                                     required=False, allow_null=True)
    observation_label = serializers.SerializerMethodField()
    assigned_to = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(),
                                                     required=False, allow_null=True)
    assigned_to_name = serializers.SerializerMethodField()
    title = serializers.CharField(max_length=200, trim_whitespace=True)
    due_date = serializers.DateField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    can_manage = serializers.SerializerMethodField()
    can_progress = serializers.SerializerMethodField()
    can_cancel = serializers.SerializerMethodField()

    class Meta:
        model = FollowUpTask
        fields = [
            "id", "title", "description", "farmer", "farmer_name", "farm", "farm_name",
            "observation", "observation_label", "assigned_to", "assigned_to_name",
            "due_date", "status", "status_display", "is_overdue", "completed_at",
            "cancellation_note", "created_at", "can_manage", "can_progress", "can_cancel",
        ]
        read_only_fields = ["id", "farmer_name", "farm_name", "observation_label",
                            "assigned_to_name", "status", "status_display", "is_overdue",
                            "completed_at", "cancellation_note", "created_at", "can_manage",
                            "can_progress", "can_cancel"]

    def validate(self, attrs):
        task = self.instance
        if task is not None:
            _unchanged_or_reject(attrs, task, "farmer",
                                 "The farmer a follow-up is owed to is fixed; raise a new "
                                 "task for the other farmer.")
            if task.status in (FollowUpTask.Status.DONE, FollowUpTask.Status.CANCELLED):
                raise serializers.ValidationError({
                    "status": (f"A {task.get_status_display().lower()} follow-up cannot be "
                               f"edited - raise a new one if the work came back.")
                })
        farmer = attrs.get("farmer") or getattr(task, "farmer", None)
        farm = attrs.get("farm", getattr(task, "farm", None))
        observation = attrs.get("observation", getattr(task, "observation", None))
        if farmer is not None:
            problems = follow_up_problems(farmer=farmer, farm=farm, observation=observation)
            if problems:
                raise serializers.ValidationError(problems)
        return attrs

    def create(self, validated_data):
        return services.create_follow_up(creator=_user_of(self), **validated_data)

    def update(self, instance, validated_data):
        return services.update_follow_up(instance.pk, _user_of(self), **validated_data)

    def get_farm_name(self, obj):
        return obj.farm.name if obj.farm_id else None

    def get_observation_label(self, obj):
        if obj.observation_id is None:
            return None
        return (f"{obj.observation.get_observation_type_display()} on "
                f"{obj.observation.crop} ({obj.observation.severity}) at "
                f"{obj.observation.farm.name}")

    def get_assigned_to_name(self, obj):
        return obj.assigned_to.username if obj.assigned_to_id else None

    def get_can_manage(self, obj):
        user = _user_of(self)
        return bool(user and user.is_authenticated
                    and services.can_manage_follow_up(obj, user))

    def get_can_progress(self, obj):
        user = _user_of(self)
        return bool(user and user.is_authenticated
                    and services.can_progress_follow_up(obj, user))

    def get_can_cancel(self, obj):
        user = _user_of(self)
        return bool(user and user.is_authenticated
                    and services.can_cancel_follow_up(obj, user))
