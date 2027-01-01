from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from soil.models import SoilTest
from soil.services import rating_for


class SoilTestSerializer(serializers.ModelSerializer):
    rating = serializers.SerializerMethodField()
    farm_name = serializers.CharField(source="farm.name", read_only=True)

    class Meta:
        model = SoilTest
        fields = [
            "id", "farmer", "farm", "farm_name", "test_date", "ph", "nitrogen",
            "phosphorus", "potassium", "organic_carbon", "sulfur", "zinc", "iron",
            "ec", "lab_name", "notes", "rating", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "farmer", "rating", "farm_name", "created_at", "updated_at"]

    def get_rating(self, obj):
        """low/medium/high per parameter; thresholds live in soil.services.SOIL_RANGES."""
        return rating_for(obj)

    def validate_farm(self, value):
        request = self.context.get("request")
        if request is not None and value.owner_id != request.user.id:
            raise serializers.ValidationError("This farm does not belong to your account.")
        return value

    def validate(self, attrs):
        # numeric ranges (pH 0-14, nutrients 0-500, OC 0-20, EC 0-10) are enforced by
        # model validators that DRF copies onto these serializer fields.
        test_date = attrs.get("test_date") or (self.instance.test_date if self.instance else None)
        if test_date and test_date > timezone.localdate() + timedelta(days=1):
            raise serializers.ValidationError(
                {"test_date": "Test date cannot be in the future."})
        return attrs
