from rest_framework import serializers

from farms.models import Farm
from recommendations.models import CropRecommendation

#: Canonical model feature order - mirrored by ai_engine.crop_recommendation.predictor.
FEATURE_ORDER = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]


class CropRecommendationSerializer(serializers.ModelSerializer):
    """Read serializer for the farmer's recommendation history."""

    farm_name = serializers.CharField(source="farm.name", read_only=True, default="")
    N = serializers.CharField(source="nitrogen", read_only=True)
    P = serializers.CharField(source="phosphorus", read_only=True)
    K = serializers.CharField(source="potassium", read_only=True)
    temperature = serializers.CharField(read_only=True)
    humidity = serializers.CharField(read_only=True)
    ph = serializers.CharField(source="soil_ph", read_only=True)
    rainfall = serializers.CharField(read_only=True)

    class Meta:
        model = CropRecommendation
        fields = [
            "id", "farm", "farm_name", "recommended_crop", "top_recommendations",
            "model_version", "N", "P", "K", "temperature", "humidity", "ph", "rainfall",
            "inputs", "created_at", "updated_at",
        ]
        read_only_fields = fields


class CropPredictSerializer(serializers.Serializer):
    """Validates the 7 agronomic inputs before the model is consulted."""

    N = serializers.DecimalField(
        max_digits=8, decimal_places=2, min_value=0, max_value=200,
        error_messages={"min_value": "N must be between 0 and 200.",
                        "max_value": "N must be between 0 and 200."})
    P = serializers.DecimalField(
        max_digits=8, decimal_places=2, min_value=0, max_value=200,
        error_messages={"min_value": "P must be between 0 and 200.",
                        "max_value": "P must be between 0 and 200."})
    K = serializers.DecimalField(
        max_digits=8, decimal_places=2, min_value=0, max_value=250,
        error_messages={"min_value": "K must be between 0 and 250.",
                        "max_value": "K must be between 0 and 250."})
    temperature = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=-5, max_value=60,
        error_messages={"min_value": "temperature must be between -5 and 60.",
                        "max_value": "temperature must be between -5 and 60."})
    humidity = serializers.DecimalField(
        max_digits=6, decimal_places=2, min_value=0, max_value=100,
        error_messages={"min_value": "humidity must be between 0 and 100.",
                        "max_value": "humidity must be between 0 and 100."})
    ph = serializers.DecimalField(
        max_digits=5, decimal_places=2, min_value=0, max_value=14,
        error_messages={"min_value": "pH must be between 0 and 14.",
                        "max_value": "pH must be between 0 and 14."})
    rainfall = serializers.DecimalField(
        max_digits=8, decimal_places=2, min_value=0, max_value=500,
        error_messages={"min_value": "rainfall must be between 0 and 500.",
                        "max_value": "rainfall must be between 0 and 500."})

    farm = serializers.PrimaryKeyRelatedField(
        queryset=Farm.objects.all(), required=False, allow_null=True)
    top_n = serializers.IntegerField(required=False, min_value=1, max_value=7, default=3)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request is not None and getattr(request, "user", None) is not None:
            # Only the farmer's own farms may be referenced by id.
            self.fields["farm"].queryset = Farm.objects.filter(owner=request.user)

    def features(self) -> dict:
        """The validated feature mapping in canonical FEATURE_ORDER."""
        return {name: self.validated_data[name] for name in FEATURE_ORDER}

    def validate_farm(self, value):
        request = self.context.get("request")
        if value is not None and request is not None and value.owner_id != request.user.id:
            raise serializers.ValidationError("You can only predict for your own farms.")
        return value
