from rest_framework import serializers

from notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    """Read-oriented serializer. Notifications are written via notifications.services.notify,
    never through the API, so every field here is read-only."""

    category_display = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id", "title", "message", "category", "category_display",
            "is_read", "link", "created_at", "read_at",
        ]
        read_only_fields = [
            "id", "title", "message", "category", "category_display",
            "is_read", "link", "created_at", "read_at",
        ]
