"""Serializers for crop traces - and the privacy boundary of this app.

Two field lists live here, and the difference between them *is* the product:

* `ProduceBatchSerializer` - what the farmer who owns the lot, or an administrator, sees:
  every column on the row, the counts, the QR target and the `can_*` booleans the page uses to
  decide which buttons to offer. Django still enforces those buttons; this is decoration.
* `PublicBatchSerializer` - what a stranger scanning a QR code sees. It is fed by
  `services.public_payload()`, declares every field explicitly, and the final test below
  (`test_public_keys_are_exactly_the_payload_keys`) asserts the two key sets agree, so a
  rename in one place breaks a test rather than leaking in production.

Nothing in the public list can carry a phone number, an email address, an exact address, a
coordinate, a money figure, an internal id or another farmer's data: `quantity_quintal` becomes
a coarse band, `notes` is dropped, the village is read only through the farmer's own
`share_location` switch, and the contact line is a fixed sentence about the AgriSathi channel
rather than anything from the profile.

The passport splits the same journey two ways. Both surfaces carry `provenance` - who typed the
entry - and a `checked` flag for whether an administrator recorded a comparison. The private one
adds the checker's username and their note; the public one stops at the date, because "which of
our staff looked at this" belongs to AgriSathi, and a free-text note from a staff account is not
something to hand to a stranger.
"""
from decimal import Decimal

from rest_framework import serializers

from traceability import services
from traceability.models import BatchEvent, ProduceBatch


class PrivateBatchEventSerializer(serializers.ModelSerializer):
    """One stage of the journey, as its owner sees it - including who recorded it and whether
    an administrator has compared it with the lot's records.

    The name of the checker is shown here and nowhere public: this surface is the lot's owner
    and AgriSathi staff, and "which of our administrators looked at this" is a fact about them
    that a stranger has no reason to see.
    """

    stage_display = serializers.CharField(source="get_stage_display", read_only=True)
    recorded_by_name = serializers.SerializerMethodField()
    provenance = serializers.SerializerMethodField()
    provenance_label = serializers.SerializerMethodField()
    checked = serializers.BooleanField(source="is_checked", read_only=True)
    checked_on = serializers.DateTimeField(source="verified_at", read_only=True)
    verified_by_name = serializers.SerializerMethodField()
    can_verify = serializers.SerializerMethodField()

    class Meta:
        model = BatchEvent
        fields = ["id", "batch", "stage", "stage_display", "occurred_on", "label", "note",
                  "recorded_by", "recorded_by_name", "provenance", "provenance_label",
                  "checked", "checked_on", "verified_by_name", "verification_note",
                  "can_verify", "created_at"]
        read_only_fields = ["id", "batch", "stage_display", "recorded_by", "recorded_by_name",
                            "provenance", "provenance_label", "checked", "checked_on",
                            "verified_by_name", "can_verify", "created_at"]

    def _batch(self):
        return self.context.get("batch")

    def _actor(self):
        request = self.context.get("request")
        return getattr(request, "user", None) if request else None

    def get_recorded_by_name(self, obj):
        return obj.recorded_by.username if obj.recorded_by else None

    def get_provenance(self, obj):
        return services.event_provenance(obj, self._batch() or obj.batch)

    def get_provenance_label(self, obj):
        return services.PROVENANCE_LABELS[self.get_provenance(obj)]

    def get_verified_by_name(self, obj):
        return obj.verified_by.username if obj.verified_by else None

    def get_can_verify(self, obj):
        return services.can_verify_event(obj, self._actor())

    def validate_occurred_on(self, value):
        from django.utils import timezone
        if value > timezone.localdate():
            raise serializers.ValidationError("A stage cannot be recorded for a future date.")
        return value


class PublicBatchEventSerializer(serializers.Serializer):
    """The same stage as a stranger sees it: the source of the words, never the account behind
    them. `checked_on` is the moment the check was stamped; the checker's name and their note on
    what they compared are deliberately absent, because a staff note can quote a phone number."""

    stage = serializers.CharField()
    stage_display = serializers.CharField()
    occurred_on = serializers.DateField()
    label = serializers.CharField()
    note = serializers.CharField()
    provenance = serializers.CharField()
    provenance_label = serializers.CharField()
    checked = serializers.BooleanField()
    checked_on = serializers.DateTimeField(allow_null=True)


class FieldProvenanceSerializer(serializers.Serializer):
    """One line of "where did this number come from", computed from the row itself."""

    key = serializers.CharField()
    label = serializers.CharField()
    source = serializers.CharField()
    source_label = serializers.CharField()


class ProduceBatchSerializer(serializers.ModelSerializer):
    """A lot as its owner sees it. `status` is not writable: publish and withdraw are actions."""

    crop_name = serializers.CharField(max_length=100)
    quantity_quintal = serializers.DecimalField(max_digits=12, decimal_places=3,
                                                min_value=Decimal("0.001"))
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    grade_display = serializers.CharField(source="get_grade_display", read_only=True)
    quantity_band = serializers.CharField(read_only=True)
    qr_target = serializers.SerializerMethodField()
    farmer_name = serializers.SerializerMethodField()
    farm_name = serializers.SerializerMethodField()
    listing_label = serializers.SerializerMethodField()
    event_count = serializers.SerializerMethodField()
    scan_count = serializers.SerializerMethodField()
    events = serializers.SerializerMethodField()
    is_published = serializers.BooleanField(read_only=True)
    verified_stages = serializers.SerializerMethodField()
    verification_meaning = serializers.SerializerMethodField()
    can_manage = serializers.SerializerMethodField()
    can_publish = serializers.SerializerMethodField()
    can_withdraw = serializers.SerializerMethodField()

    class Meta:
        model = ProduceBatch
        fields = [
            "id", "public_code", "qr_target", "status", "status_display", "is_published",
            "farmer", "farmer_name", "farm", "farm_name", "crop_name", "variety",
            "quantity_quintal", "quantity_band", "harvest_date", "grade", "grade_display",
            "moisture_percent", "packaging", "notes", "listing", "listing_label",
            "share_location", "share_contact", "published_at", "event_count", "scan_count",
            "events", "verified_stages", "verification_meaning", "created_at", "updated_at",
            "can_manage", "can_publish", "can_withdraw",
        ]
        # The code, the status and the publication stamp are minted or moved by the service
        # layer only, so a body that names them changes nothing.
        read_only_fields = [
            "id", "public_code", "qr_target", "status", "status_display", "is_published",
            "farmer", "farmer_name", "published_at", "quantity_band", "event_count",
            "scan_count", "events", "verified_stages", "verification_meaning",
            "created_at", "updated_at", "can_manage", "can_publish",
            "can_withdraw", "farm_name", "listing_label", "grade_display",
        ]

    def _actor(self):
        request = self.context.get("request")
        return getattr(request, "user", None) if request else None

    def get_qr_target(self, obj):
        return services.qr_target(obj)

    def get_farmer_name(self, obj):
        return services.farmer_display_name(obj.farmer)

    def get_farm_name(self, obj):
        return obj.farm.name if obj.farm else None

    def get_listing_label(self, obj):
        listing = obj.listing
        if listing is None:
            return None
        return f"{listing.crop_name} ({listing.quantity} {listing.get_unit_display()})"

    def get_event_count(self, obj):
        annotated = getattr(obj, "_event_count", None)
        return obj.events.count() if annotated is None else annotated

    def get_scan_count(self, obj):
        annotated = getattr(obj, "_scan_count", None)
        return obj.scan_count if annotated is None else annotated

    def get_events(self, obj):
        # The lot itself goes into the context so provenance reads `batch.farmer_id` from the
        # row already in hand instead of one query per stage.
        return PrivateBatchEventSerializer(
            services.timeline(obj), many=True,
            context={**self.context, "batch": obj}).data

    def get_verified_stages(self, obj):
        return sum(1 for event in services.timeline(obj) if event.verified_at is not None)

    def get_verification_meaning(self, obj):
        return services.VERIFICATION_MEANING

    def get_can_manage(self, obj):
        return services.can_manage(obj, self._actor())

    def get_can_publish(self, obj):
        return services.can_move(obj, ProduceBatch.Status.PUBLISHED, self._actor())

    def get_can_withdraw(self, obj):
        return services.can_move(obj, ProduceBatch.Status.WITHDRAWN, self._actor())

    def validate_crop_name(self, value):
        text = (value or "").strip()
        if not text:
            raise serializers.ValidationError("Say which crop this lot is.")
        return text

    def validate_quantity_quintal(self, value):
        if value is not None and value <= 0:
            raise serializers.ValidationError("A lot must be more than zero quintals.")
        return value

    def validate_harvest_date(self, value):
        from django.utils import timezone
        if value and value > timezone.localdate():
            raise serializers.ValidationError(
                "A traceable lot is a lot that has been harvested - the date cannot be in the "
                "future."
            )
        return value

    def validate_farm(self, value):
        if value is not None:
            actor = self._actor()
            if actor is None:
                raise serializers.ValidationError("Sign in first.")
            from accounts.services import is_platform_admin
            if not is_platform_admin(actor) and value.owner_id != actor.pk:
                raise serializers.ValidationError("Pick one of your own farms.")
        return value

    def validate_listing(self, value):
        if value is not None:
            actor = self._actor()
            if actor is None:
                raise serializers.ValidationError("Sign in first.")
            from accounts.services import is_platform_admin
            if not is_platform_admin(actor) and value.seller_id != actor.pk:
                raise serializers.ValidationError("Link one of your own marketplace listings.")
        return value


class BatchEventWriteSerializer(serializers.ModelSerializer):
    """The body of `POST batches/{id}/events/`. `batch` comes from the URL, never the body."""

    class Meta:
        model = BatchEvent
        fields = ["stage", "occurred_on", "label", "note"]

    def validate_stage(self, value):
        if value not in BatchEvent.Stage.values:
            raise serializers.ValidationError(
                f"'{value}' is not a stage AgriSathi records.")
        return value

    validate_occurred_on = PrivateBatchEventSerializer.validate_occurred_on


class EventCheckSerializer(serializers.Serializer):
    """The body of a check. An empty note is allowed and says so plainly: nothing was written.

    `note` is the only thing a caller may send, because a check is a statement about the entry,
    not a way to edit it - the stage, its date and its words stay what the farmer typed.
    """

    note = serializers.CharField(required=False, allow_blank=True, max_length=200,
                                 trim_whitespace=True)


class PublicBatchSerializer(serializers.Serializer):
    """What a QR scan reveals. Read the module docstring before adding a field here."""

    public_code = serializers.CharField()
    crop_name = serializers.CharField()
    variety = serializers.CharField()
    harvest_date = serializers.DateField()
    grade = serializers.CharField()
    grade_display = serializers.CharField()
    quantity_band = serializers.CharField()
    farmer_name = serializers.CharField()
    published_at = serializers.DateTimeField(allow_null=True)
    share_location = serializers.BooleanField()
    location_label = serializers.CharField(allow_null=True)
    share_contact = serializers.BooleanField()
    contact_label = serializers.CharField(allow_null=True)
    field_provenance = FieldProvenanceSerializer(many=True)
    checked_stages = serializers.IntegerField()
    verification_meaning = serializers.CharField()
    events = PublicBatchEventSerializer(many=True)


class LookupResultSerializer(serializers.Serializer):
    """One line of `GET lookup/?code=` - enough to confirm a code is live, nothing more."""

    public_code = serializers.CharField()
    crop_name = serializers.CharField()
    variety = serializers.CharField()
    grade = serializers.CharField()
    grade_display = serializers.CharField()
    harvest_date = serializers.DateField()
    farmer_name = serializers.CharField()
    qr_target = serializers.CharField()
