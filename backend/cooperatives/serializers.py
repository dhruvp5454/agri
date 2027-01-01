"""Serializers for cooperative societies, memberships and bulk trade.

Every field list is explicit, and everything the service owns (who the manager is, who
the farmer on a request is, statuses, `joined_on`, timestamps) is read-only. Privacy here
is done by filtering the queryset in `cooperatives/views.py`, not by hiding fields, so one
serializer serves both the manager's view of their own society and a member's view of
themselves.
"""
from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from cooperatives.models import (BulkPurchaseRequest, BulkSaleListing, Cooperative,
                                 CooperativeMember)


class CooperativeSerializer(serializers.ModelSerializer):
    """Society basics plus one honest count. Anything else about a society is members-only.

    The list/retrieve queryset annotates `_approved_member_count` in SQL; a freshly saved
    instance falls back to a single count query, the same way
    `equipment.serializers.EquipmentSerializer` handles its upcoming-booking count.
    """

    manager_username = serializers.CharField(source="manager.username", read_only=True)
    member_count = serializers.SerializerMethodField()
    registration_no = serializers.CharField(
        max_length=60, required=False, allow_blank=True,
        help_text="Declared by the manager in their own words. AgriSathi does not verify it "
                  "against any registrar, so buyers and farmers should check it themselves.",
    )

    class Meta:
        model = Cooperative
        fields = [
            "id", "name", "registration_no", "district", "state", "manager_username",
            "contact_phone", "about", "member_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "manager_username", "member_count", "created_at",
                            "updated_at"]

    def get_member_count(self, obj):
        """Approved members only - a pending request is not a member."""
        if not hasattr(obj, "_approved_member_count"):
            obj._approved_member_count = obj.memberships.filter(
                status=CooperativeMember.Status.APPROVED).count()
        return obj._approved_member_count


class CooperativeMemberSerializer(serializers.ModelSerializer):
    """One farmer's membership of one society.

    Writable: which society, and the farmer's own note. Everything the manager or the
    service decides is read-only, so a farmer cannot approve themselves from the body.
    """

    farmer_username = serializers.CharField(source="farmer.username", read_only=True)
    cooperative_name = serializers.CharField(source="cooperative.name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    joined_on = serializers.DateField(read_only=True)

    class Meta:
        model = CooperativeMember
        fields = [
            "id", "cooperative", "cooperative_name", "farmer_username", "status",
            "status_display", "note", "joined_on", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "cooperative_name", "farmer_username", "status",
                            "status_display", "joined_on", "created_at", "updated_at"]


class BulkPurchaseRequestSerializer(serializers.ModelSerializer):
    """An input ask raised by a society's manager for that society's members."""

    cooperative_name = serializers.CharField(source="cooperative.name", read_only=True)
    cooperative_state = serializers.CharField(source="cooperative.state", read_only=True)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    quantity = serializers.DecimalField(max_digits=9, decimal_places=2,
                                        min_value=Decimal("0.01"))
    budget = serializers.DecimalField(max_digits=12, decimal_places=2, required=False,
                                      allow_null=True, min_value=Decimal("0.01"))

    class Meta:
        model = BulkPurchaseRequest
        fields = [
            "id", "cooperative", "cooperative_name", "cooperative_state",
            "created_by_username", "title", "input_type", "quantity", "unit", "needed_by",
            "budget", "status", "status_display", "notes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "cooperative_name", "cooperative_state",
                            "created_by_username", "status", "status_display", "created_at",
                            "updated_at"]

    def validate_needed_by(self, value):
        """An ask for inputs needed yesterday is not an ask; the manager must say later."""
        if value is not None and value < timezone.localdate():
            raise serializers.ValidationError("Choose today or a future date to need this by.")
        return value


class BulkSaleListingSerializer(serializers.ModelSerializer):
    """Bulk produce a society offers to buyers anywhere.

    There is deliberately no total-value field: `quantity_tonnes` and
    `price_per_quintal` are in different units, and multiplying them would publish a
    number the society never quoted.
    """

    cooperative_name = serializers.CharField(source="cooperative.name", read_only=True)
    state = serializers.CharField(source="cooperative.state", read_only=True)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    quantity_tonnes = serializers.DecimalField(max_digits=9, decimal_places=2,
                                               min_value=Decimal("0.01"))
    price_per_quintal = serializers.DecimalField(max_digits=10, decimal_places=2,
                                                 min_value=Decimal("0.01"))

    class Meta:
        model = BulkSaleListing
        fields = [
            "id", "cooperative", "cooperative_name", "state", "created_by_username",
            "crop_name", "quantity_tonnes", "price_per_quintal", "available_from",
            "status", "status_display", "location", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "cooperative_name", "state", "created_by_username",
                            "status", "status_display", "created_at", "updated_at"]
