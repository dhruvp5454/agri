from django.contrib import admin

from reports.models import ReportRun


@admin.register(ReportRun)
class ReportRunAdmin(admin.ModelAdmin):
    list_display = ("id", "farmer", "report_type", "format", "row_count", "created_at")
    list_filter = ("report_type", "format", "created_at")
    search_fields = ("farmer__username",)
