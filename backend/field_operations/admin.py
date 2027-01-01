from django.contrib import admin

from field_operations.models import CropObservation, FieldVisit, FollowUpTask


@admin.register(FieldVisit)
class FieldVisitAdmin(admin.ModelAdmin):
    list_display = ("id", "officer", "farmer", "farm", "village", "purpose",
                    "scheduled_date", "slot", "status", "completed_at", "created_at")
    list_filter = ("status", "slot", "scheduled_date")
    search_fields = ("village", "purpose", "description", "outcome",
                     "officer__username", "farmer__username", "farm__name")


@admin.register(CropObservation)
class CropObservationAdmin(admin.ModelAdmin):
    list_display = ("id", "crop", "observation_type", "severity", "farm", "recorded_by",
                    "observed_on", "follow_up_required", "visit", "created_at")
    list_filter = ("observation_type", "severity", "follow_up_required", "observed_on")
    search_fields = ("crop", "notes", "farm__name", "farm__owner__username",
                     "recorded_by__username")


@admin.register(FollowUpTask)
class FollowUpTaskAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "farmer", "assigned_to", "farm", "observation",
                    "due_date", "status", "completed_at", "created_at")
    list_filter = ("status", "due_date")
    search_fields = ("title", "description", "cancellation_note", "farmer__username",
                     "assigned_to__username", "farm__name")
