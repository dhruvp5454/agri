"""Serializers for crop insurance.

Everything the pages read lives here, and nothing the service owns is writable from a request
body: the owning farmer, every status, the settlement amount, the decision notes and the
submitted/decided/closed stamps are all read-only, so a client cannot declare its own claim
settled. The `can_*` booleans are computed from the same predicates `insurance/services.py`
enforces on the locked row, so a button a farmer sees is a move Django will actually accept.
"""
from rest_framework import serializers

from accounts.services import is_platform_admin
from insurance import services
from insurance.models import (ClaimDocument, ClaimEvent, InsuranceClaim, InsurancePolicy)


def _actor(serializer):
    request = serializer.context.get("request")
    return getattr(request, "user", None) if request else None


class ClaimEventSerializer(serializers.ModelSerializer):
    """One line of a claim's audit trail. Read-only by construction."""

    actor_name = serializers.SerializerMethodField()
    from_status_display = serializers.SerializerMethodField()
    to_status_display = serializers.SerializerMethodField()

    class Meta:
        model = ClaimEvent
        fields = ["id", "actor", "actor_name", "note", "from_status", "from_status_display",
                  "to_status", "to_status_display", "created_at"]
        read_only_fields = fields

    def get_actor_name(self, obj):
        return obj.actor.username if obj.actor_id else "system"

    def get_from_status_display(self, obj):
        if not obj.from_status:
            return "New"
        return dict(InsuranceClaim.Status.choices).get(obj.from_status, obj.from_status)

    def get_to_status_display(self, obj):
        return dict(InsuranceClaim.Status.choices).get(obj.to_status, obj.to_status)


class ClaimDocumentSerializer(serializers.ModelSerializer):
    """Evidence on a claim. The file is uploaded by the actor; the URL stays private."""

    claim_label = serializers.SerializerMethodField()
    uploaded_by_name = serializers.SerializerMethodField()
    uploaded_at = serializers.DateTimeField(source="created_at", read_only=True)
    file_name = serializers.SerializerMethodField()
    file_size = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()

    class Meta:
        model = ClaimDocument
        fields = ["id", "claim", "claim_label", "file", "label", "uploaded_by",
                  "uploaded_by_name", "uploaded_at", "file_name", "file_size", "can_delete"]
        read_only_fields = ["id", "claim", "claim_label", "uploaded_by", "uploaded_by_name",
                            "uploaded_at", "file_name", "file_size", "can_delete"]

    def validate_file(self, value):
        size = getattr(value, "size", None)
        if size is not None and size > 10 * 1024 * 1024:
            raise serializers.ValidationError(
                f"This file is {size / 1048576:.1f} MB. Evidence stays under 10 MB.")
        return value

    def get_claim_label(self, obj):
        return (f"Claim #{obj.claim_id} - {obj.claim.get_loss_type_display()} on "
                f"{obj.claim.event_date}")

    def get_uploaded_by_name(self, obj):
        return obj.uploaded_by.username if obj.uploaded_by_id else None

    def get_file_name(self, obj):
        return obj.file.name.rsplit("/", 1)[-1] if obj.file else ""

    def get_file_size(self, obj):
        try:
            return obj.file.size if obj.file else None
        except (OSError, ValueError):
            return None

    def get_can_delete(self, obj):
        return services.can_delete_document(obj, _actor(self))


class InsurancePolicySerializer(serializers.ModelSerializer):
    """A policy the farmer holds. `farmer` is the caller; every derived field is read-only."""

    farmer_name = serializers.SerializerMethodField()
    farm_name = serializers.SerializerMethodField()
    cover_type_display = serializers.CharField(source="get_cover_type_display", read_only=True)
    area_unit_display = serializers.CharField(source="get_area_unit_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    renewal_due = serializers.BooleanField(read_only=True)
    days_to_end = serializers.IntegerField(read_only=True)
    claim_count = serializers.SerializerMethodField()
    can_manage = serializers.SerializerMethodField()
    scheme_name = serializers.CharField(max_length=120, trim_whitespace=True)
    insurer_name = serializers.CharField(max_length=120, trim_whitespace=True)
    policy_number = serializers.CharField(max_length=60, trim_whitespace=True)
    crop_name = serializers.CharField(max_length=100, trim_whitespace=True)

    class Meta:
        model = InsurancePolicy
        fields = [
            "id", "farmer", "farmer_name", "scheme_name", "insurer_name", "policy_number",
            "farm", "farm_name", "crop_name", "cover_type", "cover_type_display",
            "insured_area", "area_unit", "area_unit_display", "sum_insured", "premium",
            "start_date", "end_date", "status", "status_display", "renewal_due",
            "days_to_end", "notes", "claim_count", "can_manage", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "farmer", "farmer_name", "farm_name", "cover_type_display",
                            "area_unit_display", "status_display", "renewal_due",
                            "days_to_end", "claim_count", "can_manage", "created_at",
                            "updated_at"]

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "Cover cannot end before it starts."})
        return attrs

    def validate_farm(self, value):
        if value is not None:
            actor = _actor(self)
            if actor is None or value.owner_id != actor.pk:
                raise serializers.ValidationError("Link one of your own farms.")
        return value

    def create(self, validated_data):
        return services.create_policy(farmer=_actor(self), **validated_data)

    def update(self, instance, validated_data):
        return services.update_policy(instance.pk, _actor(self), **validated_data)

    def get_farmer_name(self, obj):
        return obj.farmer.username

    def get_farm_name(self, obj):
        return obj.farm.name if obj.farm_id else None

    def get_claim_count(self, obj):
        count = getattr(obj, "_claim_count", None)
        return obj.claims.count() if count is None else count

    def get_can_manage(self, obj):
        return services.can_manage_policy(obj, _actor(self))


class InsuranceClaimSerializer(serializers.ModelSerializer):
    """A claim against a policy. Read + create + a limited draft edit; status only via actions."""

    policy_label = serializers.SerializerMethodField()
    farmer_name = serializers.SerializerMethodField()
    loss_type_display = serializers.CharField(source="get_loss_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    is_open = serializers.BooleanField(read_only=True)
    days_to_decision = serializers.IntegerField(read_only=True)
    document_count = serializers.SerializerMethodField()
    can_edit = serializers.SerializerMethodField()
    can_submit = serializers.SerializerMethodField()
    can_withdraw = serializers.SerializerMethodField()
    can_request_review = serializers.SerializerMethodField()
    can_settle = serializers.SerializerMethodField()
    can_decline = serializers.SerializerMethodField()
    can_close = serializers.SerializerMethodField()
    can_delete = serializers.SerializerMethodField()
    can_add_document = serializers.SerializerMethodField()
    description = serializers.CharField(trim_whitespace=True)

    class Meta:
        model = InsuranceClaim
        fields = [
            "id", "policy", "policy_label", "farmer", "farmer_name", "loss_type",
            "loss_type_display", "event_date", "estimated_loss", "affected_area",
            "description", "insurer_reference", "next_action", "next_action_due", "status",
            "status_display", "settlement_amount", "decision_notes", "submitted_at",
            "decided_at", "closed_at", "is_open", "days_to_decision", "document_count",
            "can_edit", "can_submit", "can_withdraw", "can_request_review", "can_settle",
            "can_decline", "can_close", "can_delete", "can_add_document", "created_at",
            "updated_at",
        ]
        # The farmer on a claim is the caller; the amount, notes, status and stamps only ever
        # move through the service actions, never from a body.
        read_only_fields = [
            "id", "farmer", "farmer_name", "status", "status_display", "settlement_amount",
            "decision_notes", "submitted_at", "decided_at", "closed_at", "is_open",
            "days_to_decision", "document_count", "can_edit", "can_submit", "can_withdraw",
            "can_request_review", "can_settle", "can_decline", "can_close", "can_delete",
            "can_add_document", "policy_label", "loss_type_display", "created_at",
            "updated_at",
        ]
        extra_kwargs = {
            "policy": {"required": True},
            "loss_type": {"required": True},
            "event_date": {"required": True},
            "estimated_loss": {"required": True},
            "description": {"required": True},
        }

    def validate_policy(self, value):
        actor = _actor(self)
        if value is None:
            raise serializers.ValidationError("Pick one of your policies to claim against.")
        if actor is not None and value.farmer_id != actor.pk and not is_platform_admin(actor):
            raise serializers.ValidationError("Claim only against one of your own policies.")
        return value

    def create(self, validated_data):
        return services.create_claim(farmer=_actor(self), **validated_data)

    def update(self, instance, validated_data):
        return services.update_claim(instance.pk, _actor(self), **validated_data)

    def get_policy_label(self, obj):
        return f"{obj.policy.scheme_name} · {obj.policy.policy_number}"

    def get_farmer_name(self, obj):
        return obj.farmer.username

    def get_document_count(self, obj):
        count = getattr(obj, "_document_count", None)
        return obj.documents.count() if count is None else count

    def get_can_edit(self, obj):
        return services.can_edit_claim(obj, _actor(self))

    def get_can_submit(self, obj):
        return services.can_move(obj, _actor(self), InsuranceClaim.Status.SUBMITTED)

    def get_can_withdraw(self, obj):
        return services.can_move(obj, _actor(self), InsuranceClaim.Status.WITHDRAWN)

    def get_can_request_review(self, obj):
        return services.can_move(obj, _actor(self), InsuranceClaim.Status.UNDER_REVIEW)

    def get_can_settle(self, obj):
        return services.can_move(obj, _actor(self), InsuranceClaim.Status.SETTLED)

    def get_can_decline(self, obj):
        return services.can_move(obj, _actor(self), InsuranceClaim.Status.DECLINED)

    def get_can_close(self, obj):
        return services.can_move(obj, _actor(self), InsuranceClaim.Status.CLOSED)

    def get_can_delete(self, obj):
        return services.can_delete_claim(obj, _actor(self))

    def get_can_add_document(self, obj):
        return services.can_add_document(obj, _actor(self))
