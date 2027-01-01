from django.contrib import admin

from cooperatives.models import (BulkPurchaseRequest, BulkSaleListing, Cooperative,
                                 CooperativeMember)


@admin.register(Cooperative)
class CooperativeAdmin(admin.ModelAdmin):
    list_display = ("name", "district", "state", "manager", "registration_no",
                    "contact_phone", "created_at")
    list_filter = ("state", "district", "manager")
    search_fields = ("name", "registration_no", "district", "state", "manager__username")
    readonly_fields = ("created_at", "updated_at")


@admin.register(CooperativeMember)
class CooperativeMemberAdmin(admin.ModelAdmin):
    """Membership rows: who asked, which society, and what its manager decided."""

    list_display = ("farmer", "cooperative", "status", "joined_on", "note", "created_at")
    list_filter = ("status", "cooperative", "joined_on")
    search_fields = ("farmer__username", "cooperative__name", "note")
    readonly_fields = ("created_at", "updated_at")


@admin.register(BulkPurchaseRequest)
class BulkPurchaseRequestAdmin(admin.ModelAdmin):
    list_display = ("title", "cooperative", "input_type", "quantity", "unit", "needed_by",
                    "budget", "status", "created_by", "created_at")
    list_filter = ("status", "input_type", "cooperative")
    search_fields = ("title", "notes", "cooperative__name", "created_by__username")
    readonly_fields = ("created_at", "updated_at")


@admin.register(BulkSaleListing)
class BulkSaleListingAdmin(admin.ModelAdmin):
    list_display = ("crop_name", "cooperative", "quantity_tonnes", "price_per_quintal",
                    "available_from", "status", "location", "created_at")
    list_filter = ("status", "crop_name", "cooperative")
    search_fields = ("crop_name", "location", "cooperative__name", "cooperative__state",
                    "created_by__username")
    readonly_fields = ("created_at", "updated_at")
