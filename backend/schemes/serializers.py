from django.utils import timezone
from rest_framework import serializers

from schemes.models import DESCRIPTION_DISCLAIMER, Scheme

#: Constant returned in every payload so the UI can show a uniform caution note.
DISCLAIMER = "Eligibility must be confirmed through the official authority."


class SchemeSerializer(serializers.ModelSerializer):
    disclaimer = serializers.SerializerMethodField()
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    is_all_india = serializers.SerializerMethodField()

    class Meta:
        model = Scheme
        fields = [
            "id", "name", "short_code", "ministry", "category", "category_display",
            "description", "eligibility", "benefits", "required_documents",
            "application_steps", "official_url", "source_verified_on", "state_scope",
            "is_all_india", "is_active", "disclaimer", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_disclaimer(self, obj):
        return DISCLAIMER

    def get_is_all_india(self, obj):
        return obj.is_all_india

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Scheme name is required.")
        return value

    def validate_description(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("Description is required.")
        if not value.endswith(DESCRIPTION_DISCLAIMER):
            raise serializers.ValidationError(
                f'Scheme descriptions must end with "{DESCRIPTION_DISCLAIMER}".'
            )
        return value

    def validate_official_url(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("An official URL is required for verification.")
        return value

    def validate_state_scope(self, value):
        value = (value or "").strip() or "all"
        return value

    def validate(self, attrs):
        if attrs.get("source_verified_on") and attrs["source_verified_on"] > timezone.localdate():
            raise serializers.ValidationError(
                {"source_verified_on": "source_verified_on cannot be in the future."}
            )
        return attrs
