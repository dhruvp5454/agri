from django.contrib import admin

from logistics.models import TransportRequest, Vehicle


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ("name", "registration_no", "category", "owner", "capacity_tonnes",
                    "rate_per_km", "status", "home_location", "home_state")
    list_filter = ("category", "status", "home_state")
    search_fields = ("name", "registration_no", "home_location", "owner__username")


@admin.register(TransportRequest)
class TransportRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "cargo", "vehicle", "requester", "quantity_tonnes",
                    "pickup_date", "delivery_by", "quoted_cost", "status", "created_at")
    list_filter = ("status", "vehicle__home_state")
    search_fields = ("cargo", "pickup_location", "drop_location",
                    "vehicle__name", "vehicle__registration_no", "requester__username")
