"""Read-only view of the trail. `origin_hash` is never exposed - only that two events came
from the same place, which is the only thing an administrator needs for a burst check."""
from rest_framework import serializers

from audit.models import AuditEvent


class AuditEventSerializer(serializers.ModelSerializer):
    action_display = serializers.CharField(source="get_action_display", read_only=True)
    via_display = serializers.CharField(source="get_via_display", read_only=True)
    actor_name = serializers.SerializerMethodField()
    target_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditEvent
        fields = [
            "id",
            "action",
            "action_display",
            "actor",
            "actor_name",
            "target",
            "target_name",
            "workspace",
            "via",
            "via_display",
            "detail",
            "created_at",
        ]
        read_only_fields = fields

    def get_actor_name(self, obj):
        return obj.actor_label or "system"

    def get_target_name(self, obj):
        return obj.target_label or ""
