from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import ServiceUnavailableError, api_error_response
from core.pagination import StandardResultsPagination
from core.permissions import IsFarmer
from farms.models import Farm
from weather.models import WeatherAlert
from weather.serializers import WeatherAlertSerializer
from weather.services import get_weather_for_farm, maybe_evaluate_alerts


def _owned_farm_or_error(user, farm_id):
    """Return (farm, None) or (None, 404/400 response). Ownership is enforced here."""
    if not farm_id:
        return None, api_error_response(
            "farm_required", "Provide ?farm=<id> to get weather for one of your farms.")
    try:
        pk = int(farm_id)
    except (TypeError, ValueError):
        return None, api_error_response("farm_required", "'farm' must be a farm id.")
    farm = Farm.objects.filter(id=pk, owner=user).first()
    if farm is None:
        return None, api_error_response(
            "not_found", "Farm not found for this account.", status_code=status.HTTP_404_NOT_FOUND)
    return farm, None


def _farm_no_coordinates_response(farm):
    fallback = ""
    profile = getattr(farm.owner, "profile", None)
    if profile is not None and profile.location:
        fallback = (
            f" Your profile location '{profile.location}' is only text; accurate "
            f"forecasts need coordinates on the farm itself."
        )
    return api_error_response(
        "location_unavailable",
        "This farm has no latitude/longitude saved, so weather cannot be fetched "
        "for it." + fallback + " Add coordinates in the farm record.",
        status_code=status.HTTP_400_BAD_REQUEST,
    )


class FarmWeatherBaseView(APIView):
    permission_classes = [IsAuthenticated, IsFarmer]

    def _record(self, request):
        farm, error = _owned_farm_or_error(request.user, request.query_params.get("farm"))
        if error is not None:
            return None, None, None, error
        if farm.latitude is None or farm.longitude is None:
            return None, None, None, _farm_no_coordinates_response(farm)
        try:
            record, from_cache = get_weather_for_farm(farm)
        except ServiceUnavailableError as exc:
            # provider/network failure -> honest 503 JSON, never fabricated numbers
            return None, None, None, api_error_response(
                "service_unavailable", str(exc.detail), status_code=status.HTTP_503_SERVICE_UNAVAILABLE)
        return farm, record, from_cache, None

    def _payload(self, farm, record, from_cache):
        return {
            "farm": farm.id,
            "farm_name": farm.name,
            "latitude": str(record.latitude),
            "longitude": str(record.longitude),
            "fetched_at": record.fetched_at,
            "from_cache": from_cache,
            "cache_minutes": 30,
        }


class WeatherCurrentView(FarmWeatherBaseView):
    """GET /api/v1/weather/current/?farm=<id>"""

    def get(self, request):
        farm, record, from_cache, error = self._record(request)
        if error is not None:
            return error
        payload = self._payload(farm, record, from_cache)
        payload["current"] = record.current
        return Response(payload)


class WeatherForecastView(FarmWeatherBaseView):
    """GET /api/v1/weather/forecast/?farm=<id> - also auto-evaluates alerts when stale."""

    def get(self, request):
        farm, record, from_cache, error = self._record(request)
        if error is not None:
            return error
        # best-effort, never breaks the response
        maybe_evaluate_alerts(record)
        payload = self._payload(farm, record, from_cache)
        payload["current"] = record.current
        payload["daily"] = record.daily
        payload["source"] = "forecast-model (not an official emergency warning)"
        return Response(payload)


class WeatherAlertListView(APIView):
    """GET /api/v1/weather/alerts/ - the farmer's own alerts only."""

    permission_classes = [IsAuthenticated, IsFarmer]

    def get(self, request):
        queryset = WeatherAlert.objects.filter(farmer=request.user).select_related("farm")
        if request.query_params.get("unread") in ("1", "true", "yes"):
            queryset = queryset.filter(is_read=False)
        paginator = StandardResultsPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        data = WeatherAlertSerializer(page, many=True).data
        return paginator.get_paginated_response(data)


class WeatherAlertMarkReadView(APIView):
    """PATCH /api/v1/weather/alerts/{id}/read/ (PATCH only, by design)."""

    permission_classes = [IsAuthenticated, IsFarmer]

    def patch(self, request, pk):
        alert = get_object_or_404(WeatherAlert, pk=pk, farmer=request.user)
        alert.is_read = True
        alert.save(update_fields=["is_read", "updated_at"])
        return Response(WeatherAlertSerializer(alert).data)
