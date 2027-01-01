"""Planning serializers. Field names here are the contract the React pages compile against.

Writes delegate to ``planning.services`` so no view touches the ORM for a mutation, and
the ``can_*`` booleans come from the same service helpers the enforcing code uses.
"""
from decimal import Decimal

from rest_framework import serializers

from planning import services
from planning.models import HarvestEntry, RiskFlag, SeasonPlan


class SeasonPlanSerializer(serializers.ModelSerializer):
    farmer_name = serializers.CharField(source="farmer.username", read_only=True)
    farm_name = serializers.CharField(source="farm.name", read_only=True)
    season_display = serializers.CharField(source="get_season_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    basis_display = serializers.CharField(source="get_basis_display", read_only=True)
    confidence_display = serializers.CharField(source="get_confidence_display", read_only=True)
    projection = serializers.SerializerMethodField()
    actual_total_q = serializers.SerializerMethodField()
    variance_q = serializers.SerializerMethodField()
    variance_percent = serializers.SerializerMethodField()
    harvest_entry_count = serializers.SerializerMethodField()
    open_risk_count = serializers.SerializerMethodField()
    can_manage = serializers.SerializerMethodField()
    can_compute = serializers.SerializerMethodField()

    class Meta:
        model = SeasonPlan
        fields = [
            "id", "farmer", "farmer_name", "farm", "farm_name", "crop_name", "variety",
            "season", "season_display", "area_hectares", "sown_date",
            "expected_harvest_date", "assumed_yield_q_per_ha", "budget_cost",
            "expected_price_per_quintal", "status", "status_display", "notes",
            "expected_total_q", "projection", "projected_total_q", "projected_low_q",
            "projected_high_q", "projected_cost", "projected_revenue", "projected_margin",
            "basis", "basis_display", "confidence", "confidence_display", "assumptions",
            "projection_reason", "history_count", "computed_at",
            "actual_total_q", "variance_q", "variance_percent",
            "harvest_entry_count", "open_risk_count",
            "can_manage", "can_compute", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "farmer", "farmer_name", "farm_name", "season_display", "status",
            "status_display", "expected_total_q", "projection", "projected_total_q",
            "projected_low_q", "projected_high_q", "projected_cost", "projected_revenue",
            "projected_margin", "basis", "basis_display", "confidence", "confidence_display",
            "assumptions", "projection_reason", "projection_notes", "history_count",
            "computed_at", "actual_total_q", "variance_q", "variance_percent",
            "harvest_entry_count", "open_risk_count", "can_manage", "can_compute",
            "created_at", "updated_at",
        ]

    # ---- derived reads -----------------------------------------------------

    def _request_user(self):
        request = self.context.get("request")
        return getattr(request, "user", None) if request else None

    def get_projection(self, obj):
        return services.projection_payload(obj)

    def get_expected_total_q(self, obj):
        return obj.expected_total_q

    def get_actual_total_q(self, obj):
        total = getattr(obj, "actual_q", None)
        if total is None:
            from django.db.models import Sum
            total = obj.harvest_entries.aggregate(total=Sum("quantity_quintal"))["total"]
        return total

    def get_harvest_entry_count(self, obj):
        count = getattr(obj, "entry_count", None)
        if count is None:
            count = obj.harvest_entries.count()
        return count

    def get_open_risk_count(self, obj):
        count = getattr(obj, "open_flag_count", None)
        if count is None:
            count = obj.risk_flags.exclude(status=RiskFlag.Status.RESOLVED).count()
        return count

    def _variance(self, obj):
        """Computed only when a real harvest exists - null until then, with a reason
        available on /compare/."""
        from django.db.models import Sum
        actual = getattr(obj, "actual_q", None)
        if actual is None:
            actual = obj.harvest_entries.aggregate(total=Sum("quantity_quintal"))["total"]
        if actual is None:
            return None, None
        expected = obj.expected_total_q
        variance = Decimal(actual) - expected
        percent = (variance / expected * 100).quantize(Decimal("0.1")) if expected else None
        return variance.quantize(Decimal("0.001")), percent

    def get_variance_q(self, obj):
        return self._variance(obj)[0]

    def get_variance_percent(self, obj):
        return self._variance(obj)[1]

    def get_can_manage(self, obj):
        return services.may_manage_plan(self._request_user(), obj)

    def get_can_compute(self, obj):
        return services.may_compute_plan(self._request_user(), obj)

    # ---- validation ---------------------------------------------------------

    def validate_crop_name(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("Name the crop this plan is for.")
        return value

    def validate_farm(self, value):
        user = self._request_user()
        if user is not None and value.owner_id != user.pk \
                and not _is_admin(user):
            raise serializers.ValidationError("This farm belongs to another account.")
        return value

    def validate(self, attrs):
        sown = attrs.get("sown_date", self.instance.sown_date if self.instance else None)
        harvest = attrs.get("expected_harvest_date",
                            self.instance.expected_harvest_date if self.instance else None)
        if sown and harvest and harvest < sown:
            raise serializers.ValidationError(
                {"expected_harvest_date": "Expected harvest cannot be before the sown date."})
        return attrs


def _is_admin(user):
    from accounts.services import is_platform_admin
    return is_platform_admin(user)


class HarvestEntrySerializer(serializers.ModelSerializer):
    plan_label = serializers.CharField(source="plan.crop_name", read_only=True)
    farmer = serializers.PrimaryKeyRelatedField(source="plan.farmer", read_only=True)
    season = serializers.CharField(source="plan.get_season_display", read_only=True)
    farm_name = serializers.CharField(source="plan.farm.name", read_only=True)

    class Meta:
        model = HarvestEntry
        fields = [
            "id", "plan", "plan_label", "season", "farm_name", "farmer", "recorded_on",
            "quantity_quintal", "moisture_percent", "sold_price_per_quintal", "buyer_name",
            "note", "created_at",
        ]
        read_only_fields = ["id", "farmer", "plan_label", "season", "farm_name", "created_at"]

    def validate_plan(self, value):
        user = getattr(self.context.get("request"), "user", None)
        if user is not None and value.farmer_id != user.pk and not _is_admin(user):
            raise serializers.ValidationError("This plan belongs to another account.")
        if self.instance is None and value.status == SeasonPlan.Status.CLOSED:
            raise serializers.ValidationError(
                "This plan is closed; reopen recording by discussing with the farmer - new "
                "entries are only accepted on draft or active plans.")
        return value


class RiskFlagSerializer(serializers.ModelSerializer):
    plan_label = serializers.SerializerMethodField()
    farm_name = serializers.CharField(source="farm.name", read_only=True, default=None)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    severity_display = serializers.CharField(source="get_severity_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    can_manage = serializers.SerializerMethodField()

    class Meta:
        model = RiskFlag
        fields = [
            "id", "plan", "plan_label", "farm", "farm_name", "category", "category_display",
            "severity", "severity_display", "title", "detail", "source", "detected_on",
            "status", "status_display", "resolved_note", "can_manage",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "plan", "farm", "category", "severity", "title", "detail", "source",
            "detected_on", "status", "resolved_note", "created_at", "updated_at",
            "plan_label", "farm_name", "category_display", "severity_display",
            "status_display", "can_manage",
        ]

    def get_plan_label(self, obj):
        if obj.plan_id is None:
            return None
        return f"{obj.plan.crop_name} ({obj.plan.get_season_display()}) @ " \
               f"{obj.plan.farm.name}"

    def get_can_manage(self, obj):
        return services.may_manage_flag(self.context.get("request").user, obj) \
            if self.context.get("request") else False
