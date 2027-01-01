"""Farm Finance API - farmer-scoped transaction ledger."""
from django.db.models import Q
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from core.permissions import IsFarmer, IsOwner
from farm_finance.models import Transaction
from farm_finance.serializers import TransactionSerializer


class TransactionViewSet(viewsets.ModelViewSet):
    """CRUD over the authenticated farmer's own ledger.

    Filters (query params): type, category, farm, crop, date_from, date_to.
    Search: description (partial, case-insensitive). Ordering: date, amount.
    Pagination: standard {count, next, previous, results}, `page_size` param.

    Anti-double-counting: this ledger is the single source of monetary truth.
    Completed Orders do NOT auto-create rows here; the farmer records a
    `crop_sale` income line himself, and analytics reads only these rows.
    """

    serializer_class = TransactionSerializer
    permission_classes = [IsAuthenticated, IsFarmer, IsOwner]

    def get_queryset(self):
        qs = Transaction.objects.filter(farmer=self.request.user)
        params = self.request.query_params

        type_value = params.get("type")
        if type_value:
            qs = qs.filter(type=type_value)
        category = params.get("category")
        if category:
            qs = qs.filter(category=category)
        farm = params.get("farm")
        if farm:
            qs = qs.filter(farm_id=farm)
        crop = params.get("crop")
        if crop:
            qs = qs.filter(crop_id=crop)
        date_from = params.get("date_from")
        if date_from:
            qs = qs.filter(date__gte=date_from)
        date_to = params.get("date_to")
        if date_to:
            qs = qs.filter(date__lte=date_to)
        search = params.get("search")
        if search:
            qs = qs.filter(Q(description__icontains=search))

        ordering = params.get("ordering")
        allowed = {"date", "-date", "amount", "-amount"}
        if ordering in allowed:
            qs = qs.order_by(ordering)
        return qs

    def perform_create(self, serializer):
        # Lock the ledger to the requester; related farm/crop are restricted
        # to the farmer's own rows via the serializer field querysets.
        serializer.save(farmer=self.request.user)

    def get_object(self):
        obj = super().get_object()
        # Non-owners get a 404 (isolation), enforced by farmer-filtered queryset.
        self.check_object_permissions(self.request, obj)
        return obj
