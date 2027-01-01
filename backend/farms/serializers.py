from rest_framework import serializers

from farms.models import Farm


class FarmSerializer(serializers.ModelSerializer):
    owner = serializers.ReadOnlyField(source="owner.username")

    class Meta:
        model = Farm
        fields = [
            "id", "owner", "name", "location", "village", "district", "state",
            "latitude", "longitude", "area", "area_unit", "soil_type",
            "irrigation_method", "notes", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "owner", "created_at", "updated_at"]

    def validate(self, attrs):
        name = attrs.get("name")
        if name:
            owner = (self.context["request"].user if "request" in self.context else None)
            existing = Farm.objects.filter(owner=owner, name__iexact=name.strip())
            if self.instance:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise serializers.ValidationError({"name": "You already have a farm with this name."})
        return attrs

    def validate_area(self, value):
        if value is not None and (value <= 0 or value > 100000):
            raise serializers.ValidationError("Area must be between 0 and 100000.")
        return value

    def validate_latitude(self, value):
        if value is not None and not (-90 <= value <= 90):
            raise serializers.ValidationError("Latitude must be between -90 and 90.")
        return value

    def validate_longitude(self, value):
        if value is not None and not (-180 <= value <= 180):
            raise serializers.ValidationError("Longitude must be between -180 and 180.")
        return value

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Farm name is required.")
        return value
