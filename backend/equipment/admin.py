from django.contrib import admin

from equipment.models import Booking, Equipment, EquipmentReview, MaintenanceRecord


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "owner", "rental_price_per_day", "status",
                    "location", "state")
    list_filter = ("category", "status", "state")
    search_fields = ("name", "description", "location", "owner__username")


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("id", "equipment", "renter", "start_date", "end_date",
                    "quoted_total", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("equipment__name", "renter__username")


@admin.register(MaintenanceRecord)
class MaintenanceRecordAdmin(admin.ModelAdmin):
    list_display = ("equipment", "performed_on", "completed", "cost")
    list_filter = ("completed",)
    search_fields = ("equipment__name", "description")


@admin.register(EquipmentReview)
class EquipmentReviewAdmin(admin.ModelAdmin):
    list_display = ("equipment", "renter", "rating", "created_at")
    list_filter = ("rating",)
    search_fields = ("equipment__name", "renter__username")
    readonly_fields = ("created_at", "updated_at")
