"""Serializers for the action planner.

`FarmActionSerializer` is deliberately wide: the product brief asks a recommendation card to
show the reason, the supporting data, priority, timing, cost-or-an-explicit-no-cost, the
confidence band, the data timestamp, the method and a warning. Every one of those is a field
here, and the nulls are meaningful - `cost_min: null` plus `cost_unavailable_reason` is the
answer to "how much will this cost" when the ledger cannot say.
"""
from rest_framework import serializers

from action_planner.models import FarmAction


class FarmActionSerializer(serializers.ModelSerializer):
    farm_name = serializers.CharField(source="farm.name", read_only=True)
    crop_name = serializers.SerializerMethodField()
    priority_display = serializers.CharField(source="get_priority_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    confidence_display = serializers.CharField(source="get_confidence_display", read_only=True)
    outcome_display = serializers.SerializerMethodField()
    method_display = serializers.CharField(source="get_method_display", read_only=True)
    has_cost_band = serializers.BooleanField(read_only=True)
    task = serializers.SerializerMethodField()

    class Meta:
        model = FarmAction
        fields = [
            "id", "farm", "farm_name", "crop", "crop_name",
            "rule_key", "rule_version", "title", "reason", "detail",
            "supporting_data", "source_tables", "link",
            "priority", "priority_display", "suggested_date", "timing_note", "task_type",
            "currency", "cost_min", "cost_max", "cost_basis", "cost_unavailable_reason",
            "has_cost_band",
            "method", "method_display", "method_label",
            "confidence", "confidence_display", "confidence_reason",
            "data_as_of", "is_stale", "staleness_note", "warning",
            "status", "status_display", "decided_at", "decision_note", "scheduled_for",
            "task", "outcome", "outcome_display", "outcome_note", "outcome_recorded_at",
            "outcome_context", "generated_at", "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_crop_name(self, obj):
        return obj.crop.crop_name if obj.crop else None

    def get_outcome_display(self, obj):
        return obj.get_outcome_display() if obj.outcome else None

    def get_task(self, obj):
        """The calendar task this action became, or None. Completion lives on the task."""
        task = obj.task
        if task is None:
            return None
        return {
            "id": task.pk,
            "title": task.title,
            "due_date": task.due_date.isoformat() if task.due_date else None,
            "status": task.status,
            "status_display": task.get_status_display(),
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            "is_overdue": task.is_overdue,
            "link": "/tasks",
        }
