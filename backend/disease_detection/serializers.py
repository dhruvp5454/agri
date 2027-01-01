from rest_framework import serializers

from ai_engine.disease_detection.preprocessor import MAX_BYTES, SUPPORTED_EXTENSIONS
from disease_detection.models import Prediction


class PredictionSerializer(serializers.ModelSerializer):
    """History read serializer.

    Deliberately exposes only `image_name`/`image_size` - never a public media URL,
    so uploads stay private to the owning farmer.
    """

    image_name = serializers.SerializerMethodField()
    image_size = serializers.SerializerMethodField()

    class Meta:
        model = Prediction
        fields = [
            "id", "crop_hint", "disease_name", "confidence", "status", "raw_result",
            "image_name", "image_size", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_image_name(self, obj):
        return obj.image.name.rsplit("/", 1)[-1] if obj.image else ""

    def get_image_size(self, obj):
        try:
            return obj.image.size if obj.image else None
        except OSError:
            return None


class DiseasePredictSerializer(serializers.Serializer):
    """Multipart upload validation: jpg/png/webp only, at most 5 MB of real content."""

    image = serializers.FileField(required=True)
    crop_hint = serializers.CharField(required=False, allow_blank=True, max_length=80)
    top_n = serializers.IntegerField(required=False, min_value=1, max_value=8, default=3)

    def validate_image(self, value):
        name = (getattr(value, "name", "") or "").lower()
        if not any(name.endswith(ext) for ext in SUPPORTED_EXTENSIONS):
            raise serializers.ValidationError(
                "Unsupported file type. Upload a JPG, PNG or WEBP photo of a single leaf/plant."
            )
        declared_size = getattr(value, "size", None)
        if declared_size is not None and declared_size > MAX_BYTES:
            raise serializers.ValidationError(
                f"Image is too large ({declared_size / 1048576:.2f} MB). The limit is "
                f"{MAX_BYTES // 1048576} MB."
            )
        return value
