"""Serializers for the transporter workspace.

Everything a client must not decide for itself - who owns a vehicle, what a trip was
quoted at, where a trip sits in the status machine - is read-only here.
"""
from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from farms.models import Farm
from logistics.models import TransportRequest, Vehicle
from logistics.services import OPEN_STATUSES


class VehicleSerializer(serializers.ModelSerializer):
    owner_id = serializers.IntegerField(source="owner.id", read_only=True)
    owner_username = serializers.CharField(source="owner.username", read_only=True)
    capacity_tonnes = serializers.DecimalField(max_digits=7, decimal_places=2,
                                               min_value=Decimal("0.01"))
    rate_per_km = serializers.DecimalField(max_digits=8, decimal_places=2,
                                           min_value=Decimal("0.01"))
    base_per_trip = serializers.DecimalField(max_digits=10, decimal_places=2,
                                             min_value=Decimal("0"), required=False)
    open_requests = serializers.SerializerMethodField()

    class Meta:
        model = Vehicle
        fields = [
            "id", "owner_id", "owner_username", "name", "registration_no", "category",
            "capacity_tonnes", "rate_per_km", "base_per_trip", "home_location",
            "home_state", "status", "notes", "open_requests", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "owner_id", "owner_username", "open_requests",
                            "created_at", "updated_at"]

    def get_open_requests(self, obj):
        """Count only - who asked for a trip and where it is going stays on the trip row."""
        count = getattr(obj, "_open_requests", None)
        if count is None:
            count = obj.transport_requests.filter(status__in=OPEN_STATUSES).count()
        return count


class TransportRequestSerializer(serializers.ModelSerializer):
    vehicle_name = serializers.CharField(source="vehicle.name", read_only=True)
    vehicle_registration = serializers.CharField(source="vehicle.registration_no",
                                                read_only=True)
    owner_username = serializers.CharField(source="vehicle.owner.username", read_only=True)
    requester_username = serializers.CharField(source="requester.username", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    vehicle = serializers.PrimaryKeyRelatedField(
        queryset=Vehicle.objects.filter(status=Vehicle.Status.AVAILABLE))
    farm = serializers.PrimaryKeyRelatedField(queryset=Farm.objects.all(),
                                             required=False, allow_null=True)
    quantity_tonnes = serializers.DecimalField(max_digits=7, decimal_places=2,
                                               min_value=Decimal("0.01"))
    distance_km = serializers.DecimalField(max_digits=7, decimal_places=2,
                                           min_value=Decimal("0"), required=False,
                                           allow_null=True)

    class Meta:
        model = TransportRequest
        fields = [
            "id", "requester", "requester_username", "vehicle", "vehicle_name",
            "vehicle_registration", "owner_username", "farm", "cargo", "quantity_tonnes",
            "pickup_location", "drop_location", "distance_km", "pickup_date",
            "delivery_by", "quoted_cost", "status", "status_display", "message",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "requester", "requester_username", "vehicle_name",
                            "vehicle_registration", "owner_username", "quoted_cost",
                            "status", "status_display", "created_at", "updated_at"]

    def validate(self, attrs):
        pickup = attrs.get("pickup_date", getattr(self.instance, "pickup_date", None))
        if pickup and pickup < timezone.localdate():
            raise serializers.ValidationError({"pickup_date": "Pickup must be today or later."})
        delivery = attrs.get("delivery_by", getattr(self.instance, "delivery_by", None))
        if pickup and delivery and delivery < pickup:
            raise serializers.ValidationError(
                {"delivery_by": "Delivery date cannot be before pickup date."})
        return attrs
