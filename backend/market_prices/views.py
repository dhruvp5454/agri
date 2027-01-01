from django.db.models import Max
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.exceptions import ServiceUnavailableError, api_error_response
from market_prices import services
from market_prices.models import MarketPrice
from market_prices.serializers import MarketPriceSerializer

ORDERING_FIELDS = {"obs_date", "modal_price", "min_price", "max_price", "crop_name", "market", "state", "created_at"}


class MarketPriceViewSet(viewsets.ReadOnlyModelViewSet):
    """Mandi price history. Authenticated; public prices, honest labelling.

    Filters: crop, market, state, unit, obs_date_from/obs_date_to (also
    accepted as date_from/date_to), ordering=obs_date|modal_price (+/- prefix).
    """

    serializer_class = MarketPriceSerializer
    permission_classes = [IsAuthenticated]
    queryset = MarketPrice.objects.all()

    def _filtered_queryset(self):
        params = self.request.query_params
        qs = MarketPrice.objects.all()
        crop = params.get("crop")
        if crop:
            qs = qs.filter(crop_name__iexact=crop)
        market = params.get("market")
        if market:
            qs = qs.filter(market__icontains=market)
        state = params.get("state")
        if state:
            qs = qs.filter(state__iexact=state)
        unit = params.get("unit")
        if unit:
            qs = qs.filter(unit=unit)
        date_from = params.get("obs_date_from") or params.get("date_from")
        if date_from:
            qs = qs.filter(obs_date__gte=date_from)
        date_to = params.get("obs_date_to") or params.get("date_to")
        if date_to:
            qs = qs.filter(obs_date__lte=date_to)
        ordering = params.get("ordering", "")
        for token in ordering.split(","):
            field = token.lstrip("-")
            if field in ORDERING_FIELDS:
                return qs.order_by(token)
        return qs

    def get_queryset(self):
        return self._filtered_queryset()

    @action(detail=False, methods=["get"])
    def latest(self, request):
        """Distinct crop+market rows at the most recent obs_date per pair."""
        base = self._filtered_queryset()
        pairs = (
            base.values("crop_name", "market", "unit")
            .annotate(latest=Max("obs_date"))
        )
        ids = []
        for pair in pairs:
            row = (
                base.filter(
                    crop_name=pair["crop_name"],
                    market=pair["market"],
                    unit=pair["unit"],
                    obs_date=pair["latest"],
                )
                .order_by("-fetched_at")
                .first()
            )
            if row is not None:
                ids.append(row.id)
        qs = MarketPrice.objects.filter(id__in=ids).order_by("-obs_date", "-modal_price")
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=False, methods=["post"])
    def refresh(self, request):
        """Trigger a live agmarknet fetch. 503 when MARKET_DATA_API_KEY is unset."""
        crop = (request.data.get("crop") if hasattr(request.data, "get") else None) or request.query_params.get("crop", "")
        state = (request.data.get("state") if hasattr(request.data, "get") else None) or request.query_params.get("state", "")
        try:
            saved = services.fetch_live_prices(crop=crop, state=state)
        except ServiceUnavailableError as exc:
            # honest 503 JSON, never fabricated live prices
            return api_error_response("service_unavailable", str(exc.detail),
                                      status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response({
            "fetched": len(saved),
            "results": MarketPriceSerializer(saved, many=True).data,
        })
