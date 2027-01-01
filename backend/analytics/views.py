"""Analytics API (Feature 18) - GET-only, farmer-scoped money views.

Every endpoint reads ONLY the requester's farm_finance.Transaction rows and
delegates all math to `analytics.services` (pure Decimal functions). Nothing
here scans orders or any other app - the ledger is the single source of truth.

Service functions return Decimal; per the frontend API contract money is
serialized as strings ("8000.50"), so `to_wire` renders Decimals to 2-dp
strings at the boundary while leaving counts/years as numbers.
"""
from decimal import Decimal

from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from analytics import services
from farm_finance.models import Transaction


def to_wire(obj):
    """Recursively render Decimals as fixed 2-dp strings; keep ints/str/lists."""
    if isinstance(obj, Decimal):
        return f"{obj.quantize(Decimal('0.01')):.2f}"
    if isinstance(obj, dict):
        return {k: to_wire(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_wire(v) for v in obj]
    return obj


class BaseAnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def scoped_qs(self, request):
        date_from = services.parse_date(request.query_params.get("date_from"))
        date_to = services.parse_date(request.query_params.get("date_to"))
        farm = request.query_params.get("farm") or None
        return services.ledger_queryset(
            Transaction, request.user, date_from=date_from, date_to=date_to, farm=farm)

    def render(self, data):
        return Response(to_wire(data))


class SummaryView(BaseAnalyticsView):
    def get(self, request):
        qs = self.scoped_qs(request)
        data = services.summary(qs)
        data["generated_at"] = timezone.now().isoformat()
        return self.render(data)


class MonthlyView(BaseAnalyticsView):
    def get(self, request):
        qs = self.scoped_qs(request)
        months = request.query_params.get("months", 12)
        return self.render(services.monthly_series(qs, months=months))


class ByFarmView(BaseAnalyticsView):
    def get(self, request):
        qs = self.scoped_qs(request)
        return self.render({"by_farm": services.by_farm(qs)})


class ByCropView(BaseAnalyticsView):
    def get(self, request):
        qs = self.scoped_qs(request)
        return self.render({"by_crop": services.by_crop(qs)})


class YearlyView(BaseAnalyticsView):
    def get(self, request):
        qs = self.scoped_qs(request)
        return self.render(services.yearly_totals(qs))
