from django.contrib import admin

from crops.models import Crop


@admin.register(Crop)
class CropAdmin(admin.ModelAdmin):
    list_display = ["id", "crop_name", "variety", "farm", "season", "status",
                    "planted_date", "expected_harvest_date"]
    list_filter = ["status", "season"]
    search_fields = ["crop_name", "farm__name", "farm__owner__username"]
