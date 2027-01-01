"""Serializers for the offline ledger.

A stored `payload` is never serialized: the client already holds it locally, and echoing it
back would put free-text farm notes into every batch response. What leaves here is the
ledger's own truth - counts, status and the recorded outcome of each replay - computed by
`offline/services.py`, with `can_manage` reflecting the ownership the views enforce.
"""
from rest_framework import serializers

from offline import services
from offline.models import SyncBatch, SyncMutation


class SyncMutationSerializer(serializers.ModelSerializer):
    """One queued call and its replay outcome. `payload` is deliberately absent."""

    result_label = serializers.SerializerMethodField()

    class Meta:
        model = SyncMutation
        fields = ["id", "batch", "client_mutation_id", "method", "path", "resource",
                  "result_status", "result_ref", "error", "applied_at", "result_label",
                  "created_at", "updated_at"]
        read_only_fields = fields

    def get_result_label(self, obj):
        if obj.result_status is None:
            return "pending"
        if obj.is_applied:
            return "applied"
        return "failed"


class SyncMutationWriteSerializer(serializers.Serializer):
    """The shape of a single queued item inside a batch registration."""

    client_mutation_id = serializers.CharField(max_length=64)
    method = serializers.CharField(max_length=7)
    path = serializers.CharField(max_length=300)
    resource = serializers.CharField(max_length=40, required=False, allow_blank=True,
                                     default="")
    payload = serializers.JSONField(required=False)

    def validate_method(self, value):
        if str(value).strip().upper() not in services.ALLOWED_METHODS:
            raise serializers.ValidationError(
                f"Queued calls must be one of {', '.join(services.ALLOWED_METHODS)}.")
        return str(value).strip().upper()

    def validate_client_mutation_id(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("A mutation needs a browser-minted id.")
        return value

    def validate_payload(self, value):
        # Keep the shape as a dict; a non-object is stored as empty, never as a stray value.
        return value if isinstance(value, dict) else {}


class BatchRegistrationSerializer(serializers.Serializer):
    """Validates `POST /api/v1/offline/batches/` and hands off to the idempotent service."""

    client_batch_id = serializers.CharField(max_length=64)
    device_label = serializers.CharField(max_length=120, required=False, allow_blank=True,
                                         default="")
    # `deep=False` so one malformed item reports itself with its index, not the whole list.
    mutations = serializers.ListField(child=SyncMutationWriteSerializer(), required=False,
                                      allow_empty=True)

    def validate_client_batch_id(self, value):
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("A batch needs a browser-minted id.")
        return value

    def validate_mutations(self, value):
        return value or []


class SyncBatchSerializer(serializers.ModelSerializer):
    """A batch as listed or retrieved. Status is stored-and-derived, never writable."""

    status_display = serializers.CharField(source="get_status_display", read_only=True)
    pending_count = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()
    can_manage = serializers.SerializerMethodField()

    class Meta:
        model = SyncBatch
        fields = ["id", "client_batch_id", "device_label", "mutation_count", "applied_count",
                  "failed_count", "status", "status_display", "requested_at", "completed_at",
                  "pending_count", "created_at", "updated_at", "is_mine", "can_manage"]
        read_only_fields = fields

    def get_pending_count(self, obj):
        return obj.mutations.filter(result_status__isnull=True).count()

    def get_is_mine(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None) if request else None
        return bool(user and user.pk == obj.user_id)

    def get_can_manage(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None) if request else None
        return bool(user and user.pk == obj.user_id)


class SyncBatchDetailSerializer(SyncBatchSerializer):
    """A single batch with its mutations inline - results only, never payloads."""

    mutations = SyncMutationSerializer(many=True, read_only=True)

    class Meta(SyncBatchSerializer.Meta):
        fields = SyncBatchSerializer.Meta.fields + ["mutations"]
        read_only_fields = fields
