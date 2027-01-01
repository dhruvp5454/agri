from django.utils import timezone
from rest_framework import serializers

from calendar_tasks.models import FarmTask


class FarmTaskSerializer(serializers.ModelSerializer):
    is_overdue = serializers.SerializerMethodField()
    task_type_display = serializers.CharField(source="get_task_type_display", read_only=True)
    farm_name = serializers.CharField(source="farm.name", read_only=True, default=None)

    class Meta:
        model = FarmTask
        fields = [
            "id", "farmer", "farm", "farm_name", "crop", "title", "description",
            "task_type", "task_type_display", "due_date", "priority", "status",
            "completed_at", "notes", "is_overdue", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "farmer", "completed_at", "is_overdue", "farm_name",
                            "task_type_display", "created_at", "updated_at"]

    def get_is_overdue(self, obj):
        return obj.is_overdue

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title is required.")
        return value

    def validate_farm(self, value):
        if value is not None:
            request = self.context.get("request")
            if request is not None and value.owner_id != request.user.id:
                raise serializers.ValidationError("This farm does not belong to your account.")
        return value

    def validate(self, attrs):
        farm = attrs.get("farm", self.instance.farm if self.instance else None)
        crop = attrs.get("crop", self.instance.crop if self.instance else None)
        if crop is not None:
            if crop.farm.owner_id != self.context["request"].user.id:
                raise serializers.ValidationError({"crop": "This crop is not on one of your farms."})
            if farm is not None and crop.farm_id != farm.id:
                raise serializers.ValidationError(
                    {"crop": "The crop must be grown on the selected farm."})
        status_value = attrs.get("status")
        if status_value is not None and self.instance is not None:
            if status_value == FarmTask.Status.COMPLETED and not (
                    self.instance.completed_at or attrs.get("completed_at")):
                attrs["completed_at"] = timezone.now()
            elif status_value != FarmTask.Status.COMPLETED and self.instance.completed_at:
                attrs["completed_at"] = None
        return attrs
