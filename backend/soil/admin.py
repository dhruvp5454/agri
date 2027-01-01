from django.contrib import admin

from soil.models import SoilTest


@admin.register(SoilTest)
class SoilTestAdmin(admin.ModelAdmin):
    list_display = ("id", "farmer", "farm", "test_date", "ph", "nitrogen", "phosphorus",
                    "potassium", "organic_carbon", "ec", "lab_name")
    list_filter = ("farm", "lab_name")
    search_fields = ("farmer__username", "farm__name", "lab_name")
    date_hierarchy = "test_date"
