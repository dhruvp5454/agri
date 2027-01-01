from django.contrib import admin

from marketplace.models import ListingInquiry, ListingReview, ProduceListing


@admin.register(ProduceListing)
class ProduceListingAdmin(admin.ModelAdmin):
    list_display = ("crop_name", "seller", "quantity", "unit", "price_per_unit",
                    "status", "location", "state", "created_at")
    list_filter = ("status", "unit", "state")
    search_fields = ("crop_name", "variety", "location", "state", "seller__username")


@admin.register(ListingInquiry)
class ListingInquiryAdmin(admin.ModelAdmin):
    list_display = ("id", "listing", "buyer", "seller", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("listing__crop_name", "buyer__username", "seller__username")
    readonly_fields = ("created_at", "updated_at", "replied_at")


@admin.register(ListingReview)
class ListingReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "listing", "buyer", "seller", "rating", "created_at")
    list_filter = ("rating",)
    search_fields = ("listing__crop_name", "buyer__username", "seller__username")
    readonly_fields = ("created_at", "updated_at")
