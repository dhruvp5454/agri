from decimal import Decimal
import json

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from farmer_requests.models import (
    ContactInquiry,
    CropReliefClaim,
    CropReliefPhoto,
    InfrastructureRequest,
    SubsidyApplication,
)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_DOC_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}


def _validate_upload(file_obj, allowed_extensions, label="file"):
    if file_obj is None:
        return file_obj
    if file_obj.size > MAX_UPLOAD_BYTES:
        raise serializers.ValidationError(f"Each {label} must be 5 MB or smaller.")
    name = (getattr(file_obj, "name", "") or "").lower()
    if not any(name.endswith(ext) for ext in allowed_extensions):
        allowed = ", ".join(sorted(allowed_extensions))
        raise serializers.ValidationError(f"Unsupported {label} format. Allowed: {allowed}.")
    return file_obj


class SubsidyApplicationSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    supporting_document_url = serializers.SerializerMethodField()

    class Meta:
        model = SubsidyApplication
        fields = (
            "id",
            "reference_code",
            "subsidy_id",
            "subsidy_title",
            "authority",
            "sanctioned_amount",
            "applicant_name",
            "aadhaar_number",
            "land_area",
            "phone",
            "documents",
            "supporting_document",
            "supporting_document_url",
            "declaration_accepted",
            "status",
            "status_label",
            "step",
            "created_at",
        )
        read_only_fields = ("id", "reference_code", "status", "status_label", "step", "created_at")

    def get_supporting_document_url(self, obj):
        if not obj.supporting_document:
            return None
        return obj.supporting_document.url

    def validate_supporting_document(self, value):
        return _validate_upload(value, ALLOWED_DOC_EXTENSIONS, label="document")

    def validate_declaration_accepted(self, value):
        if not value:
            raise serializers.ValidationError("Declaration must be accepted before submitting.")
        return value

    def validate_documents(self, value):
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                return [value]
        if not isinstance(value, list):
            raise serializers.ValidationError("Documents must be a list.")
        return value


class CropReliefPhotoSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = CropReliefPhoto
        fields = ("id", "image_url", "caption", "created_at")

    def get_image_url(self, obj):
        return obj.image.url


class CropReliefClaimSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    photos = CropReliefPhotoSerializer(many=True, read_only=True)

    class Meta:
        model = CropReliefClaim
        fields = (
            "id",
            "reference_code",
            "farmer_name",
            "phone",
            "crop_name",
            "incident_date",
            "damage_cause",
            "damage_cause_label",
            "total_acres",
            "damaged_acres",
            "damage_percentage",
            "description",
            "estimated_market_loss",
            "govt_compensation_estimate",
            "insurance_claim_estimate",
            "private_assistance",
            "status",
            "status_label",
            "step",
            "photos",
            "created_at",
        )
        read_only_fields = (
            "id",
            "reference_code",
            "private_assistance",
            "status",
            "status_label",
            "step",
            "photos",
            "created_at",
        )

    def validate(self, attrs):
        total = attrs.get("total_acres")
        damaged = attrs.get("damaged_acres")
        if total is not None and damaged is not None and damaged > total:
            raise serializers.ValidationError(
                {"damaged_acres": "Damaged area cannot exceed total sown area."}
            )
        return attrs


class InfrastructureRequestSerializer(serializers.ModelSerializer):
    request_type_label = serializers.CharField(source="get_request_type_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = InfrastructureRequest
        fields = (
            "id",
            "reference_code",
            "request_type",
            "request_type_label",
            "farmer_name",
            "phone",
            "location",
            "summary",
            "estimated_cost",
            "details",
            "status",
            "status_label",
            "created_at",
        )
        read_only_fields = (
            "id",
            "reference_code",
            "request_type_label",
            "status",
            "status_label",
            "created_at",
        )

    def validate_estimated_cost(self, value):
        if value is not None and value < Decimal("0"):
            raise serializers.ValidationError("Estimated cost cannot be negative.")
        return value


class ContactInquirySerializer(serializers.ModelSerializer):
    inquiry_type_label = serializers.CharField(source="get_inquiry_type_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = ContactInquiry
        fields = (
            "id",
            "reference_code",
            "inquiry_type",
            "inquiry_type_label",
            "full_name",
            "mobile",
            "village",
            "category",
            "message",
            "photo",
            "photo_url",
            "status",
            "status_label",
            "created_at",
        )
        read_only_fields = (
            "id",
            "reference_code",
            "inquiry_type_label",
            "status",
            "status_label",
            "created_at",
        )

    def get_photo_url(self, obj):
        if not obj.photo:
            return None
        return obj.photo.url

    def validate_photo(self, value):
        return _validate_upload(value, ALLOWED_IMAGE_EXTENSIONS, label="photo")

    def validate(self, attrs):
        inquiry_type = attrs.get("inquiry_type", ContactInquiry.InquiryType.MESSAGE)
        mobile = (attrs.get("mobile") or "").strip()
        if not mobile:
            raise serializers.ValidationError({"mobile": "Mobile number is required."})
        if inquiry_type == ContactInquiry.InquiryType.MESSAGE:
            if not (attrs.get("full_name") or "").strip():
                raise serializers.ValidationError({"full_name": "Full name is required for messages."})
            if not (attrs.get("message") or "").strip():
                raise serializers.ValidationError({"message": "Message cannot be empty."})
        return attrs
