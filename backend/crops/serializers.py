from django.utils import timezone
from rest_framework import serializers

from crops.models import Crop


class CropSerializer(serializers.ModelSerializer):
    farm_owner = serializers.IntegerField(source="farm.owner_id", read_only=True)
    farm_name = serializers.CharField(source="farm.name", read_only=True)
    effective_area_unit = serializers.SerializerMethodField()

    class Meta:
        model = Crop
        fields = [
            "id", "farm", "farm_name", "farm_owner", "crop_name", "variety", "season",
            "planted_date", "expected_harvest_date", "harvested_date",
            "area", "area_unit", "effective_area_unit", "status", "notes",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "farm_owner", "farm_name", "created_at", "updated_at"]

    def get_effective_area_unit(self, obj):
        return obj.area_unit or obj.farm.area_unit

    def validate(self, attrs):
        planted = attrs.get("planted_date") or (self.instance.planted_date if self.instance else None)
        expected = (
            attrs.get("expected_harvest_date")
            or (self.instance.expected_harvest_date if self.instance else None)
        )
        if planted and expected and expected < planted:
            raise serializers.ValidationError(
                {"expected_harvest_date": "Expected harvest cannot be before the planting date."})
        harvested = attrs.get("harvested_date")
        if harvested and planted and harvested < planted:
            raise serializers.ValidationError({"harvested_date": "Harvest cannot precede planting."})
        status_value = attrs.get("status") or (self.instance.status if self.instance else None)
        if status_value == Crop.Status.HARVESTED and not (harvested or (self.instance and self.instance.harvested_date)):
            attrs.setdefault("harvested_date", timezone.localdate())
        return attrs

    def validate_crop_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Crop name is required.")
        return value
