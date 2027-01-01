from django.contrib import admin

from adminpanel.models import VerificationDecision


@admin.register(VerificationDecision)
class VerificationDecisionAdmin(admin.ModelAdmin):
    """Read-only: the approval centre writes these rows, and history is not editable."""

    list_display = ("created_at", "decision", "username_snapshot", "role_snapshot",
                    "decided_by_label", "expires_on")
    list_filter = ("decision", "role_snapshot")
    search_fields = ("username_snapshot", "reason")
    readonly_fields = [f.name for f in VerificationDecision._meta.fields]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
