from decimal import Decimal, InvalidOperation

from django.db.models import DecimalField, ExpressionWrapper, F, Q, Sum, Value
from django.db.models.functions import Coalesce
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from accounts.services import is_platform_admin
from core.permissions import IsFarmer, IsOwner, IsWarehouseOperator
from warehouse import services
from warehouse.models import StorageBooking, StorageFacility
from warehouse.serializers import StorageBookingSerializer, StorageFacilitySerializer

TONNES = DecimalField(max_digits=14, decimal_places=2)


def occupied_tonnes_expr():
    """SQL aggregate of the tonnes that physically occupy space per facility."""
    return Coalesce(
        Sum("bookings__quantity_tonnes",
            filter=Q(bookings__status__in=services.OCCUPYING), output_field=TONNES),
        Value(Decimal("0.00")),
        output_field=TONNES,
    )


class StorageFacilityViewSet(viewsets.ModelViewSet):
    """Warehouse catalogue. List/retrieve PUBLIC; only the owning operator edits a site."""

    serializer_class = StorageFacilitySerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action in ("update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsOwner()]
        return [IsAuthenticated(), IsWarehouseOperator()]

    def get_queryset(self):
        params = self.request.query_params
        qs = StorageFacility.objects.select_related("owner").annotate(
            _used_tonnes=occupied_tonnes_expr(),
        ).annotate(
            _free_tonnes=ExpressionWrapper(F("capacity_tonnes") - F("_used_tonnes"),
                                           output_field=TONNES),
        )
        state = params.get("state")
        if state:
            qs = qs.filter(state__iexact=state)
        facility_type = params.get("facility_type")
        if facility_type:
            qs = qs.filter(facility_type=facility_type)
        status_param = params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        min_free = params.get("min_free_tonnes")
        if min_free:
            try:
                tonnes = Decimal(min_free)
            except (InvalidOperation, TypeError, ValueError):
                raise ValidationError({"min_free_tonnes": "Enter a number of tonnes."})
            # Resolved in SQL against the real approved+stored totals, never in Python.
            qs = qs.filter(_free_tonnes__gte=tonnes)
        search = params.get("search")
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(location__icontains=search))
        return qs.order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class StorageBookingViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                            mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Farmers deposit produce; the facility owner decides, checks in and releases.

    Each row is readable by the depositor, the facility owner and an administrator only,
    so one queryset serves both sides of the same transaction.
    """

    serializer_class = StorageBookingSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), IsFarmer()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        qs = StorageBooking.objects.select_related("facility", "facility__owner", "depositor")
        if not is_platform_admin(user):
            qs = qs.filter(Q(depositor=user) | Q(facility__owner=user))
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        facility_param = self.request.query_params.get("facility")
        if facility_param:
            qs = qs.filter(facility_id=facility_param)
        return qs.order_by("-created_at")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        booking = services.book_storage(
            depositor=request.user,
            facility_id=data["facility"].pk,
            commodity=data["commodity"],
            quantity_tonnes=data["quantity_tonnes"],
            deposit_date=data["deposit_date"],
            expected_release_date=data.get("expected_release_date"),
            message=data.get("message", ""),
        )
        return Response(StorageBookingSerializer(booking).data, status=201)

    def _run(self, request, func):
        booking = func(self.get_object().pk, request.user)
        return Response(StorageBookingSerializer(booking).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._run(request, services.approve_booking)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._run(request, services.reject_booking)

    @action(detail=True, methods=["post"])
    def check_in(self, request, pk=None):
        return self._run(request, services.check_in_booking)

    @action(detail=True, methods=["post"])
    def release(self, request, pk=None):
        return self._run(request, services.release_booking)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._run(request, services.cancel_booking)
