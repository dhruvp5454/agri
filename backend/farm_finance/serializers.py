from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.utils import timezone
from rest_framework import serializers

from farm_finance.models import Transaction


class TransactionSerializer(serializers.ModelSerializer):
    farmer = serializers.ReadOnlyField(source="farmer.username")
    farm_name = serializers.CharField(source="farm.name", read_only=True)
    crop_label = serializers.SerializerMethodField()

    class Meta:
        model = Transaction
        fields = [
            "id", "farmer", "farm", "farm_name", "crop", "crop_label",
            "type", "category", "amount", "date", "description",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "farmer", "created_at", "updated_at"]

    def get_fields(self):
        fields = super().get_fields()
        user = self.context["request"].user if "request" in self.context else None
        if user is not None and user.is_authenticated:
            fields["farm"].queryset = fields["farm"].queryset.filter(owner=user)
            fields["crop"].queryset = fields["crop"].queryset.filter(farm__owner=user)
        return fields

    def get_crop_label(self, obj):
        if obj.crop_id is None:
            return None
        crop = obj.crop
        label = crop.crop_name
        if crop.variety:
            label = f"{label} ({crop.variety})"
        return label

    def validate_amount(self, value):
        if value is None:
            return value
        if value <= 0:
            raise serializers.ValidationError(
                "Amount must be strictly positive - the direction of money comes from `type`.")
        if value > Decimal("9999999999.99"):
            raise serializers.ValidationError("Amount is too large.")
        # Money is stored at 2 dp; refuse >2dp noise instead of silently rounding.
        if value != value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):
            raise serializers.ValidationError("Amount may have at most 2 decimal places.")
        return value

    def validate(self, attrs):
        instance = self.instance
        type_value = attrs.get("type", getattr(instance, "type", None))
        category_value = attrs.get("category", getattr(instance, "category", None))
        if type_value and category_value:
            if category_value not in Transaction._categories_for(type_value):
                raise serializers.ValidationError({
                    "category": f"'{category_value}' is not a valid category for type '{type_value}'."})
        date_value = attrs.get("date")
        if date_value is not None:
            today = timezone.localdate()
            if date_value > today + timedelta(days=366):
                raise serializers.ValidationError(
                    {"date": "Date cannot be more than one year in the future."})
        farm = attrs.get("farm", getattr(instance, "farm", None))
        crop = attrs.get("crop", getattr(instance, "crop", None))
        if farm and crop and crop.farm_id != farm.id:
            raise serializers.ValidationError(
                {"crop": "This crop does not belong to the selected farm."})
        return attrs
