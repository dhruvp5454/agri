from rest_framework import serializers

from weather.models import WeatherAlert


class WeatherAlertSerializer(serializers.ModelSerializer):
    alert_type_display = serializers.CharField(source="get_alert_type_display", read_only=True)

    class Meta:
        model = WeatherAlert
        fields = [
            "id", "farmer", "farm", "alert_type", "alert_type_display", "severity",
            "message", "source", "is_read", "date_bucket", "created_at", "updated_at",
        ]
        read_only_fields = fields
