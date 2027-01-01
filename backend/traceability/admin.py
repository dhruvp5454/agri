"""Admin surface for crop traces.

The list columns stay coarse on purpose: no `notes`, no farm address, no coordinates, no
contact detail of anybody. An administrator auditing a trace reads the lot, its publication
state and its counts, which is what oversight needs and nothing more.
"""
from django.contrib import admin

from traceability.models import BatchEvent, BatchScan, ProduceBatch


class BatchEventInline(admin.TabularInline):
    """The journey, oldest first, as recorded. Written by the app's service layer only."""

    model = BatchEvent
    extra = 0
    fields = ("stage", "occurred_on", "label", "note", "recorded_by", "created_at")
    readonly_fields = ("stage", "occurred_on", "label", "note", "recorded_by", "created_at")


@admin.register(ProduceBatch)
class ProduceBatchAdmin(admin.ModelAdmin):
    list_display = ("public_code", "crop_name", "variety", "farmer", "farm", "grade",
                    "quantity_quintal", "harvest_date", "status", "published_at",
                    "share_location", "share_contact", "scan_total", "created_at")
    list_filter = ("status", "grade", "share_location", "share_contact", "harvest_date")
    search_fields = ("public_code", "crop_name", "variety", "packaging",
                     "farmer__username", "farm__name")
    # The code is minted by the model and the publication stamp by the service layer, so
    # nobody types either here.
    readonly_fields = ("public_code", "status", "published_at", "created_at", "updated_at")
    # `status`, the code and the publication stamp belong to the service layer, so an editor
    # here cannot swap the identity a printed label points at either.
    inlines = [BatchEventInline]

    @admin.display(description="Public views")
    def scan_total(self, obj):
        return obj.scan_count


@admin.register(BatchEvent)
class BatchEventAdmin(admin.ModelAdmin):
    list_display = ("batch", "stage", "occurred_on", "label", "recorded_by", "created_at")
    list_filter = ("stage", "occurred_on")
    search_fields = ("label", "note", "batch__public_code", "batch__crop_name",
                    "recorded_by__username")
    readonly_fields = ("created_at", "updated_at")


@admin.register(BatchScan)
class BatchScanAdmin(admin.ModelAdmin):
    """Interest in a lot, and nothing else: there is no IP, user agent or place to look up."""

    list_display = ("batch", "created_at")
    list_filter = ("created_at",)
    search_fields = ("batch__public_code", "batch__crop_name")
    readonly_fields = ("batch", "user", "created_at")

    def has_add_permission(self, request):
        # A scan is a fact about somebody opening a link; nobody may hand-write one.
        return False
