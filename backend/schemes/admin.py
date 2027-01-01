from django.contrib import admin

from schemes.models import Scheme


@admin.register(Scheme)
class SchemeAdmin(admin.ModelAdmin):
    list_display = ["name", "short_code", "category", "ministry", "state_scope", "is_active", "source_verified_on"]
    list_filter = ["category", "is_active", "state_scope"]
    search_fields = ["name", "short_code", "description", "ministry"]
    ordering = ["name"]
    date_hierarchy = "source_verified_on"
