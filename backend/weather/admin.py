from django.contrib import admin

from weather.models import WeatherAlert, WeatherRecord


@admin.register(WeatherRecord)
class WeatherRecordAdmin(admin.ModelAdmin):
    list_display = ("farm", "latitude", "longitude", "fetched_at", "alerts_evaluated_at")
    list_filter = ("farm",)
    search_fields = ("farm__name",)


@admin.register(WeatherAlert)
class WeatherAlertAdmin(admin.ModelAdmin):
    list_display = ("farmer", "farm", "alert_type", "severity", "date_bucket", "is_read")
    list_filter = ("alert_type", "severity", "is_read")
    search_fields = ("farmer__username", "farm__name", "message")
