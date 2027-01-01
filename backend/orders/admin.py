from django.contrib import admin

from orders.models import DeliveryAddress, Order, OrderStatusEvent


class OrderStatusEventInline(admin.TabularInline):
    model = OrderStatusEvent
    extra = 0
    readonly_fields = ("from_status", "to_status", "actor", "created_at")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "listing", "buyer", "seller", "quantity", "total", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("buyer__username", "seller__username", "listing__crop_name")
    inlines = [OrderStatusEventInline]


@admin.register(OrderStatusEvent)
class OrderStatusEventAdmin(admin.ModelAdmin):
    list_display = ("order", "from_status", "to_status", "actor", "created_at")
    list_filter = ("to_status",)


@admin.register(DeliveryAddress)
class DeliveryAddressAdmin(admin.ModelAdmin):
    list_display = ("user", "label", "recipient_name", "city", "state", "is_default")
    list_filter = ("state", "is_default")
    search_fields = ("user__username", "recipient_name", "city", "pincode")
