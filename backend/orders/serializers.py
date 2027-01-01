from decimal import Decimal

from rest_framework import serializers

from orders.models import PAYMENT_NOTE, DeliveryAddress, Order


class OrderSerializer(serializers.ModelSerializer):
    """Order payload.

    Privacy: only usernames are exposed, never emails/phones. `payment_note`
    states honestly that AgriSathi processes no payment.
    """

    listing_crop = serializers.CharField(source="listing.crop_name", read_only=True)
    listing_unit = serializers.CharField(source="listing.unit", read_only=True)
    buyer_username = serializers.CharField(source="buyer.username", read_only=True)
    seller_username = serializers.CharField(source="seller.username", read_only=True)
    payment_note = serializers.SerializerMethodField()
    quantity = serializers.DecimalField(max_digits=12, decimal_places=2,
                                       min_value=Decimal("0.01"), write_only=False)
    delivery_address_label = serializers.CharField(
        source="delivery_address.label", read_only=True, default="")

    class Meta:
        model = Order
        fields = [
            "id", "listing", "listing_crop", "listing_unit", "quantity",
            "agreed_unit_price", "total", "status", "buyer_message",
            "delivery_address", "delivery_address_label", "delivery_name",
            "delivery_phone", "delivery_address_text",
            "buyer_username", "seller_username", "payment_note",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "listing_crop", "listing_unit", "agreed_unit_price", "total",
            "status", "delivery_address", "delivery_address_label", "delivery_name",
            "delivery_phone", "delivery_address_text",
            "buyer_username", "seller_username", "payment_note",
            "created_at", "updated_at",
        ]

    def get_payment_note(self, obj):
        return PAYMENT_NOTE


class OrderCreateInputSerializer(serializers.Serializer):
    """Create payload: listing id is resolved + locked by orders.services."""

    listing = serializers.IntegerField(min_value=1)
    quantity = serializers.DecimalField(max_digits=12, decimal_places=2,
                                        min_value=Decimal("0.01"))
    buyer_message = serializers.CharField(required=False, allow_blank=True, default="")
    delivery_address = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class DeliveryAddressSerializer(serializers.ModelSerializer):
    full_address = serializers.CharField(read_only=True)

    class Meta:
        model = DeliveryAddress
        fields = [
            "id", "label", "recipient_name", "phone", "line1", "line2", "city",
            "state", "pincode", "is_default", "full_address", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "full_address", "created_at", "updated_at"]

    def validate_phone(self, value):
        cleaned = value.replace("+", "", 1).replace("-", "", 1).replace(" ", "", 1)
        if not cleaned.isdigit() or not (7 <= len(cleaned) <= 15):
            raise serializers.ValidationError("Enter a phone number of 7-15 digits.")
        return value

    def validate_pincode(self, value):
        cleaned = (value or "").strip()
        if cleaned and (not cleaned.isdigit() or len(cleaned) != 6):
            raise serializers.ValidationError("An Indian PIN code is 6 digits.")
        return cleaned
