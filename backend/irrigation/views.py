from datetime import timedelta

from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import api_error_response
from core.permissions import IsFarmer, IsOwner
from farms.models import Farm
from irrigation.models import Device, IrrigationEvent, IrrigationSchedule, SensorReading
from irrigation.serializers import (
    DeviceSerializer,
    IrrigationEventSerializer,
    IrrigationScheduleSerializer,
    SensorReadingSerializer,
    TelemetrySerializer,
)
from irrigation.services import recommend_for_user


class IrrigationScheduleViewSet(viewsets.ModelViewSet):
    """CRUD for the farmer's irrigation schedules + complete action."""

    serializer_class = IrrigationScheduleSerializer
    permission_classes = [IsAuthenticated, IsFarmer, IsOwner]

    def get_queryset(self):
        qs = IrrigationSchedule.objects.filter(farmer=self.request.user).select_related(
            "farm", "crop").prefetch_related("events")
        params = self.request.query_params
        if params.get("farm"):
            qs = qs.filter(farm_id=params["farm"])
        if params.get("active") in ("1", "true", "yes"):
            qs = qs.filter(active=True)
        elif params.get("active") in ("0", "false", "no"):
            qs = qs.filter(active=False)
        return qs

    def perform_create(self, serializer):
        serializer.save(farmer=self.request.user)

    @action(detail=True, methods=["post"], url_path="complete")
    def complete(self, request, pk=None):
        schedule = self.get_object()
        serializer = IrrigationEventSerializer(data={
            "done_date": request.data.get("done_date") or timezone.localdate().isoformat(),
            "water_amount": request.data.get("water_amount"),
            "notes": request.data.get("notes", ""),
        })
        serializer.is_valid(raise_exception=True)
        event = serializer.save(schedule=schedule)
        base = max(schedule.next_due_date, timezone.localdate())
        schedule.next_due_date = base + timedelta(days=schedule.frequency_days)
        schedule.save(update_fields=["next_due_date", "updated_at"])
        return Response({
            "schedule": IrrigationScheduleSerializer(schedule, context={"request": request}).data,
            "event": IrrigationEventSerializer(event).data,
        }, status=200)


class IrrigationRecommendationView(APIView):
    """GET /api/v1/irrigation/recommendations/ (optional ?farm=<id>)."""

    permission_classes = [IsAuthenticated, IsFarmer]

    def get(self, request):
        farm = None
        farm_id = request.query_params.get("farm")
        if farm_id:
            farm = Farm.objects.filter(id=farm_id, owner=request.user).first()
            if farm is None:
                return api_error_response(
                    "not_found", "Farm not found for this account.", status_code=404)
        recommendations = recommend_for_user(request.user, farm=farm)
        return Response({"count": len(recommendations), "recommendations": recommendations})


class DeviceViewSet(viewsets.ModelViewSet):
    """A farmer's registered sensor nodes. The API key is returned exactly once."""

    serializer_class = DeviceSerializer
    permission_classes = [IsAuthenticated, IsFarmer, IsOwner]

    def get_queryset(self):
        qs = Device.objects.filter(farmer=self.request.user).select_related("farm")
        params = self.request.query_params
        if params.get("farm"):
            qs = qs.filter(farm_id=params["farm"])
        if params.get("active") in ("1", "true", "yes"):
            qs = qs.filter(active=True)
        return qs

    def perform_create(self, serializer):
        serializer.save(farmer=self.request.user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        device = serializer.save(farmer=request.user)
        key = device.set_key()
        data = DeviceSerializer(device, context={"request": request}).data
        data["api_key"] = key
        data["api_key_notice"] = (
            "Copy this key now. It is stored only as a hash and cannot be shown again; "
            "rotate it if it is lost."
        )
        return Response(data, status=201)

    @action(detail=True, methods=["post"], url_path="rotate-key")
    def rotate_key(self, request, pk=None):
        device = self.get_object()
        key = device.set_key()
        return Response({
            "success": True,
            "device_id": device.device_id,
            "api_key": key,
            "api_key_notice": "The previous key no longer works. Copy this one now.",
        })

    @action(detail=True, methods=["get"])
    def readings(self, request, pk=None):
        device = self.get_object()
        rows = device.readings.all()[:100]
        return Response({
            "success": True,
            "device_id": device.device_id,
            "mode": device.mode,
            "count": len(rows),
            "results": SensorReadingSerializer(rows, many=True).data,
        })


class SensorReadingViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin,
                           viewsets.GenericViewSet):
    """Readings belonging to this account's devices, newest first."""

    serializer_class = SensorReadingSerializer
    permission_classes = [IsAuthenticated, IsFarmer]

    def get_queryset(self):
        qs = SensorReading.objects.filter(
            device__farmer=self.request.user).select_related("device")
        params = self.request.query_params
        if params.get("device"):
            qs = qs.filter(device_id=params["device"])
        if params.get("farm"):
            qs = qs.filter(device__farm_id=params["farm"])
        if params.get("source"):
            qs = qs.filter(source=params["source"])
        return qs


class DeviceTelemetryView(APIView):
    """POST /api/v1/irrigation/telemetry/ - the device-to-server ingestion endpoint.

    Credentials are the device id plus its `X-Device-Key` header. No user session is
    involved, so this view removes JWT authentication entirely. A wrong key and an
    unknown device get the same 401 sentence.
    """

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "anon"
    serializer_class = TelemetrySerializer

    def post(self, request):
        serializer = TelemetrySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        key = request.headers.get("X-Device-Key", "")
        device = Device.objects.filter(device_id__iexact=data["device_id"]).first()
        if device is None or not device.active or not device.check_key(key):
            return api_error_response(
                "invalid_device_credentials",
                "Unknown device or invalid device key.",
                status_code=401,
            )

        source = (SensorReading.Source.SIMULATED
                  if device.mode == Device.Mode.SIMULATED
                  else SensorReading.Source.DEVICE)
        reading = SensorReading.objects.create(
            device=device,
            soil_moisture=data.get("soil_moisture"),
            temperature=data.get("temperature"),
            humidity=data.get("humidity"),
            pump_status=data.get("pump_status", SensorReading.PumpStatus.UNKNOWN),
            recorded_at=data.get("recorded_at") or timezone.now(),
            source=source,
        )
        device.last_seen_at = timezone.now()
        device.save(update_fields=["last_seen_at", "updated_at"])
        return Response({
            "success": True,
            "reading": SensorReadingSerializer(reading).data,
        }, status=201)
