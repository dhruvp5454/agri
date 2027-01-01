from rest_framework import serializers

from market_prices.models import MarketPrice


class MarketPriceSerializer(serializers.ModelSerializer):
    # Honest labelling: the UI uses is_sample_data + last_updated to tell the
    # farmer whether they are looking at live feed data or bundled samples.
    is_sample_data = serializers.BooleanField(read_only=True)
    last_updated = serializers.DateTimeField(source="fetched_at", read_only=True)

    class Meta:
        model = MarketPrice
        fields = [
            "id", "crop_name", "market", "state", "district",
            "min_price", "max_price", "modal_price", "unit",
            "obs_date", "source", "fetched_at",
            "is_sample_data", "last_updated",
        ]
        read_only_fields = fields
