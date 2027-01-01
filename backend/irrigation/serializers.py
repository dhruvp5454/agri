from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from irrigation.models import Device, IrrigationEvent, IrrigationSchedule, SensorReading


class IrrigationEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = IrrigationEvent
        fields = ["id", "schedule", "done_date", "water_amount", "notes", "created_at"]
        read_only_fields = ["id", "schedule", "created_at"]


class IrrigationScheduleSerializer(serializers.ModelSerializer):
    method = serializers.ChoiceField(choices=IrrigationSchedule.Method.choices, required=False)
    events = IrrigationEventSerializer(many=True, read_only=True)
    farm_name = serializers.CharField(source="farm.name", read_only=True)
    crop_name = serializers.CharField(source="crop.crop_name", read_only=True, default=None)

    class Meta:
        model = IrrigationSchedule
        fields = [
            "id", "farmer", "farm", "farm_name", "crop", "crop_name", "method",
            "frequency_days", "amount_note", "assumptions", "active", "next_due_date",
            "events", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "farmer", "assumptions", "events", "farm_name",
                            "crop_name", "created_at", "updated_at"]

    def validate_farm(self, value):
        request = self.context.get("request")
        if request is not None and value.owner_id != request.user.id:
            raise serializers.ValidationError("This farm does not belong to your account.")
        return value

    def validate(self, attrs):
        farm = attrs.get("farm") or (self.instance.farm if self.instance else None)
        crop = attrs.get("crop", self.instance.crop if self.instance else None)
        if crop is not None and farm is not None and crop.farm_id != farm.id:
            raise serializers.ValidationError(
                {"crop": "The crop must be grown on the selected farm."})
        method = attrs.get("method") or (self.instance.method if self.instance else None)
        if not method and farm is not None:
            # inherit the farm default on create (still editable later)
            attrs["method"] = farm.irrigation_method
        return attrs

    def validate_next_due_date(self, value):
        if value and value < timezone.localdate():
            raise serializers.ValidationError(
                "Next due date cannot be in the past; set it today or later.")
        return value


class SensorReadingSerializer(serializers.ModelSerializer):
    source_label = serializers.CharField(source="get_source_display", read_only=True)
    device_id = serializers.CharField(source="device.device_id", read_only=True)
    device_name = serializers.CharField(source="device.name", read_only=True)

    class Meta:
        model = SensorReading
        fields = [
            "id", "device", "device_id", "device_name", "soil_moisture", "temperature",
            "humidity", "pump_status", "source", "source_label", "recorded_at",
            "created_at",
        ]
        read_only_fields = fields


class DeviceSerializer(serializers.ModelSerializer):
    farm_name = serializers.CharField(source="farm.name", read_only=True)
    latest_reading = serializers.SerializerMethodField()
    reading_count = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = [
            "id", "farm", "farm_name", "name", "device_id", "mode", "active",
            "last_seen_at", "notes", "latest_reading", "reading_count",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "farm_name", "last_seen_at", "latest_reading",
                            "reading_count", "created_at", "updated_at"]

    def validate_device_id(self, value):
        cleaned = value.strip().upper()
        if not cleaned:
            raise serializers.ValidationError("A device id is required.")
        qs = Device.objects.filter(device_id__iexact=cleaned)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This device id is already registered.")
        return cleaned

    def validate_farm(self, value):
        request = self.context.get("request")
        if request is not None and value.owner_id != request.user.id:
            raise serializers.ValidationError("This farm does not belong to your account.")
        return value

    def get_latest_reading(self, obj):
        reading = obj.readings.first()
        return SensorReadingSerializer(reading).data if reading else None

    def get_reading_count(self, obj):
        return obj.readings.count()


class TelemetrySerializer(serializers.Serializer):
    """The payload a device posts. Only measurements; no pump command is accepted."""

    device_id = serializers.CharField(max_length=40)
    soil_moisture = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, allow_null=True,
        min_value=0, max_value=100)
    temperature = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, allow_null=True,
        min_value=-20, max_value=60)
    humidity = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, allow_null=True,
        min_value=0, max_value=100)
    pump_status = serializers.ChoiceField(
        choices=SensorReading.PumpStatus.choices, required=False,
        default=SensorReading.PumpStatus.UNKNOWN)
    recorded_at = serializers.DateTimeField(required=False)

    def validate_device_id(self, value):
        return value.strip().upper()

    def validate_recorded_at(self, value):
        now = timezone.now()
        if value > now + timedelta(minutes=10):
            raise serializers.ValidationError(
                "The reading timestamp is in the future; check the device clock.")
        return value

    def validate(self, attrs):
        if all(attrs.get(field) is None for field in
               ("soil_moisture", "temperature", "humidity")):
            raise serializers.ValidationError(
                "Send at least one of soil_moisture, temperature or humidity.")
        return attrs
