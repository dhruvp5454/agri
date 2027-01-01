from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.permissions import IsFarmer
from crops.models import Crop
from crops.serializers import CropSerializer


class CropViewSet(viewsets.ModelViewSet):
    """Crop records scoped to farms owned by the authenticated farmer."""

    serializer_class = CropSerializer
    permission_classes = [IsAuthenticated, IsFarmer]
    filterset_fields = ["status", "season", "farm"]
    search_fields = ["crop_name", "variety", "farm__name"]
    ordering_fields = ["created_at", "expected_harvest_date", "planted_date"]

    def get_queryset(self):
        return Crop.objects.filter(farm__owner=self.request.user).select_related("farm")

    def perform_create(self, serializer):
        farm = serializer.validated_data.get("farm")
        if farm is None or farm.owner_id != self.request.user.id:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"farm": "You can only add crops to your own farms."})
        serializer.save()

    def perform_update(self, serializer):
        farm = serializer.validated_data.get("farm")
        if farm is not None and farm.owner_id != self.request.user.id:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"farm": "You can only move crops to your own farms."})
        serializer.save()

    @action(detail=False, methods=["get"])
    def upcoming_harvests(self, request):
        horizon_end = timezone.localdate() + timezone.timedelta(days=45)
        crops = (
            self.get_queryset()
            .filter(status=Crop.Status.ACTIVE, expected_harvest_date__gte=timezone.localdate(),
                    expected_harvest_date__lte=horizon_end)
            .order_by("expected_harvest_date")
        )
        return Response({"results": self.get_serializer(crops, many=True).data})

    @action(detail=False, methods=["get"])
    def summary(self, request):
        qs = self.get_queryset()
        return Response({
            "total": qs.count(),
            "active": qs.filter(status=Crop.Status.ACTIVE).count(),
            "planned": qs.filter(status=Crop.Status.PLANNED).count(),
            "harvested": qs.filter(status=Crop.Status.HARVESTED).count(),
            "cancelled": qs.filter(status=Crop.Status.CANCELLED).count(),
        })
