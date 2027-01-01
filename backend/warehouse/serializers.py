from decimal import Decimal

from rest_framework import serializers

from warehouse import services
from warehouse.models import StorageBooking, StorageFacility


class StorageFacilitySerializer(serializers.ModelSerializer):
    owner_id = serializers.IntegerField(source="owner.id", read_only=True)
    owner_username = serializers.CharField(source="owner.username", read_only=True)
    capacity_tonnes = serializers.DecimalField(max_digits=8, decimal_places=2,
                                               min_value=Decimal("0.01"))
    rate_per_tonne_day = serializers.DecimalField(max_digits=8, decimal_places=2,
                                                  min_value=Decimal("0.01"))
    power_backup_hours = serializers.DecimalField(max_digits=5, decimal_places=1,
                                                  min_value=Decimal("0"), required=False,
                                                  allow_null=True)
    used_tonnes = serializers.SerializerMethodField()
    free_tonnes = serializers.SerializerMethodField()
    certification = serializers.CharField(max_length=120, required=False, allow_blank=True,
                                          help_text="A licence or certification number the "
                                                    "operator declares in their own words. "
                                                    "AgriSathi never verifies it.")

    class Meta:
        model = StorageFacility
        fields = [
            "id", "owner_id", "owner_username", "name", "location", "state", "facility_type",
            "capacity_tonnes", "rate_per_tonne_day", "power_backup_hours", "certification",
            "status", "description", "used_tonnes", "free_tonnes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "owner_id", "owner_username", "used_tonnes", "free_tonnes",
                            "created_at", "updated_at"]

    def _occupied(self, obj):
        """Approved + stored tonnes. The list queryset pre-aggregates it in SQL; a bare
        instance (e.g. just created) falls back to one aggregate query."""
        if not hasattr(obj, "_usage_cache"):
            used = getattr(obj, "_used_tonnes", None)
            obj._usage_cache = (services.as_tonnes(used) if used is not None
                                 else services.facility_usage(obj)["used_tonnes"])
        return obj._usage_cache

    def get_used_tonnes(self, obj):
        return self._occupied(obj)

    def get_free_tonnes(self, obj):
        return obj.capacity_tonnes - self._occupied(obj)


class StorageBookingSerializer(serializers.ModelSerializer):
    facility_name = serializers.CharField(source="facility.name", read_only=True)
    facility_state = serializers.CharField(source="facility.state", read_only=True)
    facility_owner_username = serializers.CharField(source="facility.owner.username",
                                                    read_only=True)
    depositor_username = serializers.CharField(source="depositor.username", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    storage_days = serializers.IntegerField(read_only=True)
    charges = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    quantity_tonnes = serializers.DecimalField(max_digits=7, decimal_places=2,
                                               min_value=Decimal("0.01"))

    class Meta:
        model = StorageBooking
        fields = [
            "id", "depositor_username", "facility", "facility_name", "facility_state",
            "facility_owner_username", "commodity", "quantity_tonnes", "deposit_date",
            "expected_release_date", "actual_release_date", "storage_days", "charges",
            "status", "status_display", "message", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "depositor_username", "facility_name", "facility_state",
            "facility_owner_username", "actual_release_date", "storage_days", "charges",
            "status", "status_display", "created_at", "updated_at",
        ]
