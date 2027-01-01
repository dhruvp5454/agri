from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from core.permissions import IsFarmer, IsOwner
from farms.models import Farm
from farms.serializers import FarmSerializer


class FarmViewSet(viewsets.ModelViewSet):
    """CRUD for the authenticated farmer's own farms."""

    serializer_class = FarmSerializer
    permission_classes = [IsAuthenticated, IsFarmer, IsOwner]
    filterset_fields = ["soil_type", "area_unit", "irrigation_method"]
    search_fields = ["name", "location", "village", "district", "state"]
    ordering_fields = ["created_at", "name", "area"]

    def get_queryset(self):
        return Farm.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
