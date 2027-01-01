from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.permissions import IsFarmer, IsOwner
from soil.models import SoilTest
from soil.serializers import SoilTestSerializer
from soil.services import build_guidance


class SoilTestViewSet(viewsets.ModelViewSet):
    """CRUD for the farmer's own soil tests + guidance endpoint."""

    serializer_class = SoilTestSerializer
    permission_classes = [IsAuthenticated, IsFarmer, IsOwner]

    def get_queryset(self):
        qs = SoilTest.objects.filter(farmer=self.request.user).select_related("farm")
        params = self.request.query_params
        farm = params.get("farm")
        if farm:
            qs = qs.filter(farm_id=farm)
        start = params.get("start_date")
        end = params.get("end_date")
        if start:
            qs = qs.filter(test_date__gte=start)
        if end:
            qs = qs.filter(test_date__lte=end)
        return qs

    def perform_create(self, serializer):
        serializer.save(farmer=self.request.user)

    @action(detail=True, methods=["get"], url_path="guidance")
    def guidance(self, request, pk=None):
        soil_test = self.get_object()
        return Response(build_guidance(soil_test))
