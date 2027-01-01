"""Copilot admin - oversight of saved brief snapshots only.

`sections`/`source_counts` are the farmer's own aggregate snapshot; they are shown read-only
and never summarised into a list column, so no private line ever scrolls past in the change
list. There is nothing here to write: a brief is captured by the farmer from the app, not
composed in admin.
"""
from django.contrib import admin

from copilot.models import CopilotBrief


@admin.register(CopilotBrief)
class CopilotBriefAdmin(admin.ModelAdmin):
    list_display = ("id", "farmer", "farm", "mode", "headline", "generated_at", "created_at")
    list_filter = ("mode", "generated_at", "farm")
    search_fields = ("farmer__username", "headline", "farm__name")
    readonly_fields = ("farmer", "farm", "generated_at", "mode", "model_label", "headline",
                       "sections", "source_counts", "created_at", "updated_at")
    date_hierarchy = "generated_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        # Snapshots are immutable: viewing is enough, editing a stored brief would rewrite history.
        return False
