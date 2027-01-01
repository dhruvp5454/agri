"""Admin registration for the planner.

Read-only for the platform's own records: a suggestion, a dismissal or a recorded outcome is
evidence about what the app told a farmer, so editing it from Django admin would corrupt the
explanation the farmer saw. Deletion is left available for genuine data-cleanup work.
"""
from django.contrib import admin

from action_planner.models import FarmAction


class FarmActionAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "farmer", "farm", "crop", "rule_key", "priority",
                    "status", "suggested_date", "outcome", "data_as_of", "created_at")
    list_filter = ("status", "priority", "outcome", "method", "rule_key")
    search_fields = ("title", "reason", "rule_key", "farmer__username", "farm__name")
    date_hierarchy = "generated_at"
    readonly_fields = tuple(field.name for field in FarmAction._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


admin.site.register(FarmAction, FarmActionAdmin)
