"""Serializers for the copilot.

A *live* brief is a plain dict produced by `copilot.services.build_brief` and returned
directly, so it has no model serializer - its shape is documented in the module report and
rendered by `src/pages/copilot/Copilot.jsx`. What this file serializes is the one thing the
copilot ever stores: a saved `CopilotBrief` snapshot, with owner-derived booleans so the
page only offers a delete on the farmer's own rows.
"""
from rest_framework import serializers

from copilot.models import CopilotBrief


class CopilotBriefSerializer(serializers.ModelSerializer):
    """A saved daily-brief snapshot. `sections` / `source_counts` are the verbatim snapshot."""

    mode_display = serializers.CharField(source="get_mode_display", read_only=True)
    farm_name = serializers.SerializerMethodField()
    section_count = serializers.SerializerMethodField()
    item_count = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()

    class Meta:
        model = CopilotBrief
        fields = [
            "id", "farmer", "farm", "farm_name", "generated_at", "mode", "mode_display",
            "model_label", "headline", "sections", "source_counts", "section_count",
            "item_count", "created_at", "can_delete",
        ]
        read_only_fields = [
            "id", "farmer", "farm", "farm_name", "generated_at", "mode", "mode_display",
            "model_label", "headline", "sections", "source_counts", "section_count",
            "item_count", "created_at", "can_delete",
        ]

    def get_farm_name(self, obj):
        return obj.farm.name if obj.farm else None

    def get_section_count(self, obj):
        return len(obj.sections or [])

    def get_item_count(self, obj):
        return sum(len(section.get("items", [])) for section in (obj.sections or []))

    def get_can_delete(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None) if request else None
        return bool(user and user.is_authenticated and obj.farmer_id == user.pk)
