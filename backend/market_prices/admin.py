from django.contrib import admin

from market_prices.models import MarketPrice


@admin.register(MarketPrice)
class MarketPriceAdmin(admin.ModelAdmin):
    list_display = ("crop_name", "market", "state", "obs_date", "modal_price", "unit", "source")
    list_filter = ("state", "unit", "source", "obs_date")
    search_fields = ("crop_name", "market", "state", "district")
    ordering = ("-obs_date",)
