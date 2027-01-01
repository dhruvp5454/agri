from django.contrib import admin

from farms.models import Farm


@admin.register(Farm)
class FarmAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "owner", "location", "area", "area_unit", "soil_type", "created_at"]
    list_filter = ["soil_type", "area_unit", "irrigation_method"]
    search_fields = ["name", "location", "owner__username"]
