from django.contrib import admin

from warehouse.models import StorageBooking, StorageFacility


@admin.register(StorageFacility)
class StorageFacilityAdmin(admin.ModelAdmin):
    list_display = ("name", "facility_type", "owner", "location", "state", "capacity_tonnes",
                    "rate_per_tonne_day", "status", "created_at")
    list_filter = ("facility_type", "status", "state")
    search_fields = ("name", "location", "description", "certification", "owner__username")


@admin.register(StorageBooking)
class StorageBookingAdmin(admin.ModelAdmin):
    list_display = ("id", "commodity", "facility", "depositor", "quantity_tonnes",
                    "deposit_date", "actual_release_date", "storage_days", "charges",
                    "status", "created_at")
    list_filter = ("status", "facility__facility_type")
    search_fields = ("commodity", "facility__name", "depositor__username")
