"""Admin oversight of crop insurance records.

AgriSathi staff read the whole book here. The status stamps and the settlement fields are
read-only in the admin too, mirroring the API: they only ever change through the service, so
an admin editing a status by hand would create a ClaimEvent-less row the claim timeline cannot
explain.
"""
from django.contrib import admin

from insurance.models import ClaimDocument, ClaimEvent, InsuranceClaim, InsurancePolicy


class ClaimEventInline(admin.TabularInline):
    model = ClaimEvent
    extra = 0
    fields = ("actor", "from_status", "to_status", "note", "created_at")
    readonly_fields = ("actor", "from_status", "to_status", "note", "created_at")


class ClaimDocumentInline(admin.TabularInline):
    model = ClaimDocument
    extra = 0
    fields = ("file", "label", "uploaded_by", "created_at")
    readonly_fields = ("created_at",)


@admin.register(InsurancePolicy)
class InsurancePolicyAdmin(admin.ModelAdmin):
    list_display = ("policy_number", "farmer", "scheme_name", "insurer_name", "crop_name",
                    "cover_type", "status", "start_date", "end_date", "sum_insured", "premium")
    list_filter = ("status", "cover_type", "area_unit", "insurer_name")
    search_fields = ("policy_number", "scheme_name", "insurer_name", "crop_name",
                    "farmer__username", "notes")
    readonly_fields = ("created_at", "updated_at")
    autocomplete_fields = ("farmer",)


@admin.register(InsuranceClaim)
class InsuranceClaimAdmin(admin.ModelAdmin):
    list_display = ("id", "policy", "farmer", "loss_type", "event_date", "status",
                    "estimated_loss", "settlement_amount", "submitted_at", "decided_at")
    list_filter = ("status", "loss_type")
    search_fields = ("policy__policy_number", "farmer__username", "description",
                    "insurer_reference", "decision_notes")
    # Status, the decision stamps and the settlement fields are the service's, not the
    # admin form's: they change only via the claim actions so every move keeps its audit row.
    readonly_fields = ("status", "settlement_amount", "decision_notes", "submitted_at",
                       "decided_at", "closed_at", "created_at", "updated_at")
    autocomplete_fields = ("policy", "farmer")
    inlines = [ClaimDocumentInline, ClaimEventInline]


@admin.register(ClaimDocument)
class ClaimDocumentAdmin(admin.ModelAdmin):
    list_display = ("id", "claim", "label", "uploaded_by", "created_at")
    list_filter = ("uploaded_by",)
    search_fields = ("label", "claim__policy__policy_number", "uploaded_by__username")
    readonly_fields = ("created_at", "updated_at")


@admin.register(ClaimEvent)
class ClaimEventAdmin(admin.ModelAdmin):
    list_display = ("id", "claim", "actor", "from_status", "to_status", "created_at")
    list_filter = ("to_status", "from_status")
    search_fields = ("note", "claim__policy__policy_number", "actor__username")
    readonly_fields = ("created_at",)
