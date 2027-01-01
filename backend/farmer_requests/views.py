from django.db import transaction
from django.db.models import Q
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from assistant.services import build_farm_context
from farmer_requests.assistant_engine import ask_farmer_assistant

from farmer_requests.models import (
    ContactInquiry,
    CropReliefClaim,
    CropReliefPhoto,
    InfrastructureRequest,
    SubsidyApplication,
)
from farmer_requests.serializers import (
    ALLOWED_IMAGE_EXTENSIONS,
    ContactInquirySerializer,
    CropReliefClaimSerializer,
    InfrastructureRequestSerializer,
    MAX_UPLOAD_BYTES,
    SubsidyApplicationSerializer,
)


def _reference_codes(request):
    raw = request.query_params.get("codes", "")
    return [c.strip() for c in raw.split(",") if c.strip()][:50]


def _scoped_queryset(queryset, request, user_field="farmer"):
    """Return records owned by the logged-in user and/or explicitly matched by reference codes.

    Anonymous callers with no `?codes=` receive an empty list rather than other farmers' data.
    """
    codes = _reference_codes(request)
    user = request.user
    if user and user.is_authenticated:
        if user.is_staff:
            return queryset.filter(reference_code__in=codes) if codes else queryset
        if codes:
            return queryset.filter(Q(**{user_field: user}) | Q(reference_code__in=codes))
        return queryset.filter(**{user_field: user})
    if codes:
        return queryset.filter(reference_code__in=codes)
    return queryset.none()


class SubsidyApplicationViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """GET/POST /api/v1/intake/subsidies/ - persistent online subsidy applications."""

    serializer_class = SubsidyApplicationSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return _scoped_queryset(SubsidyApplication.objects.all(), self.request, user_field="farmer")

    def perform_create(self, serializer):
        farmer = self.request.user if self.request.user.is_authenticated else None
        serializer.save(farmer=farmer)


class CropReliefClaimViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """GET/POST /api/v1/intake/crop-relief/ - disaster crop loss claims with photo uploads."""

    serializer_class = CropReliefClaimSerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return _scoped_queryset(
            CropReliefClaim.objects.prefetch_related("photos"),
            self.request,
            user_field="farmer",
        )

    def create(self, request, *args, **kwargs):
        photos = request.FILES.getlist("photos")
        for photo in photos:
            if photo.size > MAX_UPLOAD_BYTES:
                raise serializers.ValidationError({"photos": "Each photo must be 5 MB or smaller."})
            name = (getattr(photo, "name", "") or "").lower()
            if not any(name.endswith(ext) for ext in ALLOWED_IMAGE_EXTENSIONS):
                allowed = ", ".join(sorted(ALLOWED_IMAGE_EXTENSIONS))
                raise serializers.ValidationError(
                    {"photos": f"Unsupported photo format. Allowed: {allowed}."}
                )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        farmer = request.user if request.user.is_authenticated else None

        with transaction.atomic():
            claim = serializer.save(farmer=farmer)
            for photo in photos[:6]:
                CropReliefPhoto.objects.create(claim=claim, image=photo)

        out = self.get_serializer(claim)
        headers = self.get_success_headers(out.data)
        return Response(out.data, status=status.HTTP_201_CREATED, headers=headers)


class InfrastructureRequestViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """GET/POST /api/v1/intake/infrastructure/ - well, irrigation & cold storage requests."""

    serializer_class = InfrastructureRequestSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = _scoped_queryset(InfrastructureRequest.objects.all(), self.request, user_field="farmer")
        req_type = (self.request.query_params.get("request_type") or "").strip()
        if req_type:
            qs = qs.filter(request_type=req_type)
        return qs

    def perform_create(self, serializer):
        farmer = self.request.user if self.request.user.is_authenticated else None
        serializer.save(farmer=farmer)


class ContactInquiryViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """GET/POST /api/v1/intake/contact/ - public contact messages (with photo) & callbacks."""

    serializer_class = ContactInquirySerializer
    permission_classes = [AllowAny]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return _scoped_queryset(ContactInquiry.objects.all(), self.request, user_field="user")

    def perform_create(self, serializer):
        user = self.request.user if self.request.user.is_authenticated else None
        serializer.save(user=user)


class PublicFarmerAssistantSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=1500, trim_whitespace=True)
    language = serializers.ChoiceField(choices=["gu", "hi", "en"], default="gu", required=False)
    history = serializers.ListField(
        child=serializers.DictField(), required=False, default=list, max_length=20
    )


class PublicFarmerAssistantView(APIView):
    """Public multilingual farming assistant backed by live LLM or local agronomy engine."""

    permission_classes = [AllowAny]
    throttle_scope = "chat"

    def post(self, request):
        serializer = PublicFarmerAssistantSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        farm_context = ""
        if request.user and request.user.is_authenticated:
            try:
                farm_context = build_farm_context(request.user)
            except Exception:
                farm_context = ""
        result = ask_farmer_assistant(
            message=data["message"],
            language=data.get("language", "gu"),
            history=data.get("history") or (),
            farm_context=farm_context,
        )
        return Response(result, status=status.HTTP_200_OK)
