from decimal import Decimal

from rest_framework import serializers

from orders.models import Order
from marketplace.models import ListingInquiry, ListingReview, ProduceListing


class ProduceListingSerializer(serializers.ModelSerializer):
    """Public listing payload.

    Privacy: exposes only seller_id + seller_username - never email/phone.
    """

    seller_id = serializers.IntegerField(source="seller.id", read_only=True)
    seller_username = serializers.CharField(source="seller.username", read_only=True)
    available_quantity = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01")
    )
    price_per_unit = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01")
    )
    rating_average = serializers.SerializerMethodField()
    review_count = serializers.SerializerMethodField()

    class Meta:
        model = ProduceListing
        fields = [
            "id", "seller_id", "seller_username", "farm", "crop_name", "description",
            "variety", "quantity", "available_quantity", "unit", "price_per_unit",
            "harvest_date", "location", "state", "status", "photos",
            "rating_average", "review_count", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "seller_id", "seller_username", "available_quantity",
                            "rating_average", "review_count", "created_at", "updated_at"]

    def get_rating_average(self, obj):
        annotated = getattr(obj, "review_average", None)
        if annotated is not None:
            return round(float(annotated), 2)
        from django.db.models import Avg
        value = obj.reviews.aggregate(avg=Avg("rating"))["avg"]
        return round(float(value), 2) if value is not None else None

    def get_review_count(self, obj):
        annotated = getattr(obj, "review_total", None)
        if annotated is not None:
            return int(annotated)
        return obj.reviews.count()

    def validate_status(self, value):
        instance = self.instance
        if instance is not None and instance.status == ProduceListing.Status.REMOVED \
                and value != ProduceListing.Status.REMOVED:
            raise serializers.ValidationError(
                "A removed listing cannot be relisted; create a new listing instead."
            )
        return value


class ListingInquirySerializer(serializers.ModelSerializer):
    listing_crop = serializers.CharField(source="listing.crop_name", read_only=True)
    buyer_username = serializers.CharField(source="buyer.username", read_only=True)
    seller_username = serializers.CharField(source="seller.username", read_only=True)

    class Meta:
        model = ListingInquiry
        fields = [
            "id", "listing", "listing_crop", "buyer_username", "seller_username",
            "message", "reply", "replied_at", "status", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "listing_crop", "buyer_username", "seller_username",
                            "reply", "replied_at", "status", "created_at", "updated_at"]

    def validate_listing(self, value):
        request = self.context.get("request")
        if request is not None:
            if value.seller_id == request.user.id:
                raise serializers.ValidationError("You cannot inquire about your own listing.")
            if value.status != ProduceListing.Status.AVAILABLE:
                raise serializers.ValidationError(
                    "This listing is not accepting new inquiries.")
        return value

    def validate_message(self, value):
        cleaned = (value or "").strip()
        if len(cleaned) < 5:
            raise serializers.ValidationError("Write at least a short question.")
        return cleaned

    def create(self, validated_data):
        listing = validated_data["listing"]
        return ListingInquiry.objects.create(
            listing=listing,
            buyer=self.context["request"].user,
            seller=listing.seller,
            message=validated_data["message"],
        )


class ListingReviewSerializer(serializers.ModelSerializer):
    order = serializers.PrimaryKeyRelatedField(queryset=Order.objects.all())
    buyer_username = serializers.CharField(source="buyer.username", read_only=True)
    listing_crop = serializers.CharField(source="listing.crop_name", read_only=True)

    class Meta:
        model = ListingReview
        fields = [
            "id", "order", "listing", "listing_crop", "buyer_username", "rating",
            "comment", "seller_reply", "created_at",
        ]
        read_only_fields = ["id", "listing", "listing_crop", "buyer_username",
                            "seller_reply", "created_at"]

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError("Choose between 1 and 5 stars.")
        return value

    def validate(self, attrs):
        order = attrs["order"]
        request = self.context["request"]
        if order.buyer_id != request.user.id:
            raise serializers.ValidationError(
                {"order": "You can only review your own completed order."})
        if order.status != "completed":
            raise serializers.ValidationError(
                {"order": "Reviews open once the order is completed."})
        if ListingReview.objects.filter(order=order).exists():
            raise serializers.ValidationError(
                {"order": "This order has already been reviewed."})
        return attrs

    def create(self, validated_data):
        order = validated_data["order"]
        return ListingReview.objects.create(
            order=order,
            listing=order.listing,
            buyer=order.buyer,
            seller=order.seller,
            rating=validated_data["rating"],
            comment=validated_data.get("comment", ""),
        )
