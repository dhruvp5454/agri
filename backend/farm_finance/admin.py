from django.contrib import admin

from farm_finance.models import Transaction


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("id", "farmer", "type", "category", "amount", "date", "farm", "crop")
    list_filter = ("type", "category", "date")
    search_fields = ("farmer__username", "description")
    autocomplete_fields = ()
