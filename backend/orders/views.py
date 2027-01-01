from django.db import transaction
from django.db.models import Q
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.permissions import IsBuyer
from orders import services
from orders.models import DeliveryAddress, Order
from orders.serializers import (
    DeliveryAddressSerializer,
    OrderCreateInputSerializer,
    OrderSerializer,
)


class OrderViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                   mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Orders where the user is buyer OR seller. Status changes only via the
    accept/reject/complete/cancel action endpoints; the state machine lives in
    orders.services and is enforced server-side."""

    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer

    def get_permissions(self):
        # Placing a purchase request is a buyer action; reading either side of an
        # order stays open to both parties, which get_queryset already filters.
        if self.action == "create":
            return [IsAuthenticated(), IsBuyer()]
        return super().get_permissions()

    def get_queryset(self):
        return (
            Order.objects.filter(Q(buyer=self.request.user) | Q(seller=self.request.user))
            .select_related("listing", "buyer", "seller")
        )

    def create(self, request, *args, **kwargs):
        input_serializer = OrderCreateInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        address = None
        address_id = input_serializer.validated_data.get("delivery_address")
        if address_id:
            address = DeliveryAddress.objects.filter(
                pk=address_id, user=request.user).first()
            if address is None:
                return Response(
                    {"success": False, "error": {
                        "code": "invalid_address",
                        "message": "That delivery address does not belong to your account.",
                        "errors": {"delivery_address": "Choose one of your saved addresses."},
                    }},
                    status=400,
                )
        order = services.create_order(
            listing_id=input_serializer.validated_data["listing"],
            buyer=request.user,
            quantity=input_serializer.validated_data["quantity"],
            message=input_serializer.validated_data.get("buyer_message", ""),
            delivery_address=address,
        )
        return Response(OrderSerializer(order).data, status=201)

    def _transition(self, request, to_status):
        order = services.transition(
            order_id=self.get_object().pk, to_status=to_status, actor=request.user
        )
        return Response(OrderSerializer(order).data)

    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        return self._transition(request, Order.Status.ACCEPTED)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._transition(request, Order.Status.REJECTED)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        return self._transition(request, Order.Status.COMPLETED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._transition(request, Order.Status.CANCELLED)


class DeliveryAddressViewSet(viewsets.ModelViewSet):
    """A signed-in account's own delivery addresses."""

    serializer_class = DeliveryAddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return DeliveryAddress.objects.filter(user=self.request.user)

    @transaction.atomic
    def perform_create(self, serializer):
        make_default = serializer.validated_data.get("is_default") or not             DeliveryAddress.objects.filter(user=self.request.user).exists()
        if make_default:
            DeliveryAddress.objects.filter(user=self.request.user).update(is_default=False)
        serializer.save(user=self.request.user, is_default=make_default)

    @transaction.atomic
    def perform_update(self, serializer):
        if serializer.validated_data.get("is_default"):
            DeliveryAddress.objects.filter(user=self.request.user).exclude(
                pk=serializer.instance.pk).update(is_default=False)
        serializer.save()

    @action(detail=True, methods=["post"], url_path="make-default")
    def make_default(self, request, pk=None):
        address = self.get_object()
        DeliveryAddress.objects.filter(user=request.user).update(is_default=False)
        address.is_default = True
        address.save(update_fields=["is_default", "updated_at"])
        return Response(DeliveryAddressSerializer(address).data)
