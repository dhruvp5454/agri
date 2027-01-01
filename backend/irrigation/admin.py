from django.contrib import admin

from irrigation.models import Device, IrrigationEvent, IrrigationSchedule, SensorReading


class IrrigationEventInline(admin.TabularInline):
    model = IrrigationEvent
    extra = 0


@admin.register(IrrigationSchedule)
class IrrigationScheduleAdmin(admin.ModelAdmin):
    list_display = ("farmer", "farm", "crop", "method", "frequency_days",
                    "next_due_date", "active")
    list_filter = ("active", "method")
    search_fields = ("farmer__username", "farm__name")
    inlines = [IrrigationEventInline]


@admin.register(IrrigationEvent)
class IrrigationEventAdmin(admin.ModelAdmin):
    list_display = ("schedule", "done_date", "water_amount", "notes")
    search_fields = ("schedule__farm__name",)


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ("device_id", "name", "farmer", "farm", "mode", "active", "last_seen_at")
    list_filter = ("mode", "active")
    search_fields = ("device_id", "name", "farmer__username", "farm__name")
    readonly_fields = ("key_hash", "last_seen_at", "created_at", "updated_at")


@admin.register(SensorReading)
class SensorReadingAdmin(admin.ModelAdmin):
    list_display = ("device", "soil_moisture", "temperature", "humidity",
                    "pump_status", "source", "recorded_at")
    list_filter = ("source", "pump_status")
    search_fields = ("device__device_id", "device__name")
    readonly_fields = ("created_at", "updated_at")
