from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from equipment.models import Booking, Equipment, EquipmentReview, MaintenanceRecord


class EquipmentSerializer(serializers.ModelSerializer):
    owner_id = serializers.IntegerField(source="owner.id", read_only=True)
    owner_username = serializers.CharField(source="owner.username", read_only=True)
    rental_price_per_day = serializers.DecimalField(max_digits=12, decimal_places=2,
                                                    min_value=Decimal("0.01"))
    deposit = serializers.DecimalField(max_digits=12, decimal_places=2,
                                       min_value=Decimal("0"), required=False,
                                       allow_null=True)
    upcoming_approved_bookings = serializers.SerializerMethodField()
    rating_average = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()
    last_maintenance_on = serializers.SerializerMethodField()

    class Meta:
        model = Equipment
        fields = [
            "id", "owner_id", "owner_username", "name", "description", "category",
            "rental_price_per_day", "deposit", "location", "state",
            "available_from", "available_to", "status", "photo",
            "upcoming_approved_bookings", "rating_average", "review_count",
            "last_maintenance_on", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "owner_id", "owner_username", "upcoming_approved_bookings",
                            "rating_average", "review_count", "last_maintenance_on",
                            "created_at", "updated_at"]

    def get_upcoming_approved_bookings(self, obj):
        """Count only - other renters' identities/dates stay private."""
        if not hasattr(obj, "_upcoming_count"):
            obj._upcoming_count = obj.bookings.filter(
                status=Booking.Status.APPROVED,
                end_date__gte=timezone.localdate(),
            ).count()
        return obj._upcoming_count

    def get_rating_average(self, obj):
        annotated = getattr(obj, "review_average", None)
        if annotated is not None:
            return round(float(annotated), 2)
        from django.db.models import Avg
        value = obj.reviews.aggregate(avg=Avg("rating"))["avg"]
        return round(float(value), 2) if value is not None else None

    def get_review_count(self, obj):
        annotated = getattr(obj, "review_total", None)
        if annotated is not None:
            return int(annotated)
        return obj.reviews.count()

    def get_last_maintenance_on(self, obj):
        annotated = getattr(obj, "last_service_on", None)
        if annotated is not None:
            return annotated
        record = obj.maintenance_records.first()
        return record.performed_on if record else None

    def validate(self, attrs):
        start = attrs.get("available_from", getattr(self.instance, "available_from", None))
        end = attrs.get("available_to", getattr(self.instance, "available_to", None))
        if start and end and end < start:
            raise serializers.ValidationError(
                {"available_to": "Unavailable window ends before it starts."})
        return attrs


class BookingSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    owner_username = serializers.CharField(source="equipment.owner.username", read_only=True)
    renter_username = serializers.CharField(source="renter.username", read_only=True)
    total_days = serializers.IntegerField(read_only=True)

    class Meta:
        model = Booking
        fields = [
            "id", "equipment", "equipment_name", "owner_username", "renter_username",
            "start_date", "end_date", "total_days", "quoted_total",
            "status", "message", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "equipment_name", "owner_username", "renter_username",
                            "total_days", "quoted_total", "status", "created_at", "updated_at"]


class MaintenanceRecordSerializer(serializers.ModelSerializer):
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)

    class Meta:
        model = MaintenanceRecord
        fields = [
            "id", "equipment", "equipment_name", "performed_on", "description",
            "cost", "completed", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "equipment_name", "created_at", "updated_at"]

    def validate_equipment(self, value):
        request = self.context.get("request")
        if request is not None and value.owner_id != request.user.id:
            raise serializers.ValidationError("This machine does not belong to your account.")
        return value

    def validate_description(self, value):
        cleaned = (value or "").strip()
        if len(cleaned) < 4:
            raise serializers.ValidationError("Describe the work in a few words.")
        return cleaned


class EquipmentReviewSerializer(serializers.ModelSerializer):
    booking = serializers.PrimaryKeyRelatedField(queryset=Booking.objects.all())
    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    renter_username = serializers.CharField(source="renter.username", read_only=True)

    class Meta:
        model = EquipmentReview
        fields = [
            "id", "booking", "equipment", "equipment_name", "renter_username",
            "rating", "comment", "provider_reply", "created_at",
        ]
        read_only_fields = ["id", "equipment", "equipment_name", "renter_username",
                            "provider_reply", "created_at"]

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError("Choose between 1 and 5 stars.")
        return value

    def validate(self, attrs):
        booking = attrs["booking"]
        request = self.context["request"]
        if booking.renter_id != request.user.id:
            raise serializers.ValidationError(
                {"booking": "You can only review your own booking."})
        if booking.status != Booking.Status.COMPLETED:
            raise serializers.ValidationError(
                {"booking": "Reviews open once the booking is completed."})
        if EquipmentReview.objects.filter(booking=booking).exists():
            raise serializers.ValidationError(
                {"booking": "This booking has already been reviewed."})
        return attrs

    def create(self, validated_data):
        booking = validated_data["booking"]
        return EquipmentReview.objects.create(
            booking=booking,
            equipment=booking.equipment,
            renter=booking.renter,
            owner=booking.equipment.owner,
            rating=validated_data["rating"],
            comment=validated_data.get("comment", ""),
        )
