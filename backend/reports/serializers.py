from rest_framework import serializers

from reports.models import ReportRun


class ReportRunSerializer(serializers.ModelSerializer):
    farmer = serializers.ReadOnlyField(source="farmer.username")
    report_type_display = serializers.CharField(source="get_report_type_display", read_only=True)

    class Meta:
        model = ReportRun
        fields = [
            "id", "farmer", "report_type", "report_type_display",
            "params", "format", "row_count", "created_at",
        ]
        read_only_fields = fields
