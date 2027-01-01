"""Transport catalogue and trip workflow endpoints.

Reads on `/transport/requests/` are filtered to rows the caller is actually a party to,
so a trip is invisible - not merely refused - to everybody else. The status actions do
nothing but call the service layer, which is where the who-may-act rules live.
"""
from django.db.models import Count, Q
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from accounts.models import Role
from accounts.services import is_platform_admin
from core.permissions import AnyWorkspace, IsOwner, IsTransporter
from logistics import services
from logistics.models import TransportRequest, Vehicle
from logistics.serializers import TransportRequestSerializer, VehicleSerializer


class VehicleViewSet(viewsets.ModelViewSet):
    """Vehicle catalogue. List/retrieve PUBLIC; listing a vehicle needs the Transporter
    workspace, changing one needs to be its owner."""

    serializer_class = VehicleSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action in ("update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsOwner()]
        return [IsAuthenticated(), IsTransporter()]

    def get_queryset(self):
        params = self.request.query_params
        qs = Vehicle.objects.select_related("owner")
        state = params.get("state")
        if state:
            qs = qs.filter(home_state__iexact=state)
        category = params.get("category")
        if category:
            qs = qs.filter(category=category)
        status_param = params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        search = params.get("search")
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(registration_no__icontains=search))
        user = self.request.user
        if params.get("mine") in ("1", "true") and user.is_authenticated:
            qs = qs.filter(owner=user)
        # Annotating clears the model's Meta ordering, so it is restated here: a paged
        # catalogue without a stable order can skip rows between pages.
        return qs.annotate(_open_requests=Count(
            "transport_requests", filter=Q(transport_requests__status__in=services.OPEN_STATUSES))
        ).order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class TransportRequestViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                              mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """The requester books a trip; the vehicle owner accepts, rejects, sends it off and
    delivers it; only the requester can cancel, and only until it is on the road."""

    serializer_class = TransportRequestSerializer
    permission_classes = [IsAuthenticated]
    # Booking a truck is a farmer/buyer action too, and a transporter may need a peer's
    # vehicle - so the create gate takes any of these workspaces, and nothing else.
    required_roles = (Role.FARMER, Role.BUYER, Role.TRANSPORTER)

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), AnyWorkspace()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        qs = TransportRequest.objects.select_related(
            "vehicle", "vehicle__owner", "requester", "farm")
        if not is_platform_admin(user):
            qs = qs.filter(Q(requester=user) | Q(vehicle__owner=user))
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        vehicle_param = self.request.query_params.get("vehicle")
        if vehicle_param:
            qs = qs.filter(vehicle_id=vehicle_param)
        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        trip = services.create_request(
            requester=request.user,
            vehicle_id=data["vehicle"].pk,
            cargo=data["cargo"],
            quantity_tonnes=data["quantity_tonnes"],
            pickup_location=data["pickup_location"],
            drop_location=data["drop_location"],
            pickup_date=data["pickup_date"],
            distance_km=data.get("distance_km"),
            delivery_by=data.get("delivery_by"),
            farm=data.get("farm"),
            message=data.get("message", ""),
        )
        return Response(TransportRequestSerializer(trip).data, status=201)

    def _run(self, request, func):
        trip = func(self.get_object().pk, request.user)
        return Response(TransportRequestSerializer(trip).data)

    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        return self._run(request, services.accept_request)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._run(request, services.reject_request)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        return self._run(request, services.start_trip)

    @action(detail=True, methods=["post"])
    def deliver(self, request, pk=None):
        return self._run(request, services.deliver_trip)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._run(request, services.cancel_request)
