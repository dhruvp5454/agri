from django.contrib import admin

from planning.models import HarvestEntry, RiskFlag, SeasonPlan


@admin.register(SeasonPlan)
class SeasonPlanAdmin(admin.ModelAdmin):
    list_display = ("id", "crop_name", "variety", "season", "status", "farmer", "farm",
                    "area_hectares", "assumed_yield_q_per_ha", "expected_harvest_date",
                    "basis", "confidence", "computed_at", "created_at")
    list_filter = ("status", "season", "basis", "confidence")
    search_fields = ("crop_name", "variety", "notes",
                     "farmer__username", "farm__name")
    readonly_fields = ("projected_total_q", "projected_low_q", "projected_high_q",
                       "projected_cost", "projected_revenue", "projected_margin",
                       "basis", "confidence", "assumptions", "projection_reason",
                       "projection_notes", "history_count", "computed_at")

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("farmer", "farm")


class HarvestEntryInline(admin.TabularInline):
    model = HarvestEntry
    extra = 0
    fields = ("recorded_on", "quantity_quintal", "moisture_percent",
              "sold_price_per_quintal", "buyer_name", "note")


@admin.register(HarvestEntry)
class HarvestEntryAdmin(admin.ModelAdmin):
    list_display = ("id", "plan", "recorded_on", "quantity_quintal", "moisture_percent",
                    "sold_price_per_quintal", "buyer_name", "created_at")
    list_filter = ("recorded_on",)
    search_fields = ("buyer_name", "note", "plan__crop_name",
                     "plan__farmer__username", "plan__farm__name")

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("plan", "plan__farmer")


@admin.register(RiskFlag)
class RiskFlagAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "category", "severity", "status", "source",
                    "plan", "farm", "detected_on", "created_at")
    list_filter = ("status", "severity", "category", "source", "detected_on")
    search_fields = ("title", "detail", "resolved_note", "plan__crop_name",
                     "farm__name", "plan__farmer__username")

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("plan", "farm")
