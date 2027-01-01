"""Weather provider service + cache + model-based alert generation.

Default provider is Open-Meteo (no API key required). If `settings.WEATHER_API_KEY`
is configured and `settings.WEATHER_PROVIDER == "openweathermap"`, the OpenWeatherMap
provider is used instead. Network/parse failures ALWAYS raise
`core.exceptions.ServiceUnavailableError` - we never crash and never fabricate numbers.
"""
import json
import logging
import urllib.error
import urllib.request
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.exceptions import ServiceUnavailableError
from weather.models import WeatherAlert, WeatherRecord

logger = logging.getLogger(__name__)

CACHE_MINUTES = 30           # a cached WeatherRecord younger than this is reused as-is
ALERT_EVAL_HOURS = 1         # auto re-evaluate alerts on forecast fetch when stale
DISCLAIMER = "forecast-model (not an official emergency warning)"

OPEN_METEO_URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude={lat}&longitude={lng}"
    "&current=temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m"
    "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,weather_code"
    "&timezone=auto"
)
OWM_CURRENT_URL = (
    "https://api.openweathermap.org/data/2.5/weather"
    "?lat={lat}&lon={lng}&units=metric&appid={key}"
)
OWM_FORECAST_URL = (
    "https://api.openweathermap.org/data/2.5/forecast"
    "?lat={lat}&lon={lng}&units=metric&cnt=40&appid={key}"
)

# WMO weather interpretation codes (used by Open-Meteo) -> human text.
WMO_WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}

# OpenWeatherMap short codes -> same human vocabulary.
OWM_CODE_MAP = {
    "Clear": "Clear sky",
    "Clouds": "Cloudy",
    "Rain": "Rain",
    "Drizzle": "Drizzle",
    "Thunderstorm": "Thunderstorm",
    "Snow": "Snowfall",
    "Mist": "Fog",
    "Smoke": "Haze/smoke",
    "Haze": "Haze",
    "Dust": "Dust",
    "Fog": "Fog",
    "Sand": "Sandstorm",
    "Ash": "Volcanic ash",
    "Squall": "Squall",
    "Tornado": "Tornado",
}


def weather_text_for_code(code):
    try:
        return WMO_WEATHER_CODES.get(int(code), f"Unknown conditions (code {code})")
    except (TypeError, ValueError):
        return "Unknown conditions"


def _http_get_json(url, provider):
    request = urllib.request.Request(url, headers={"User-Agent": "AgriSathi/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise ServiceUnavailableError(
            f"Weather provider '{provider}' could not be reached or returned unreadable "
            f"data ({exc.__class__.__name__}). Showing cached readings only - no numbers "
            f"were invented."
        ) from exc
    if not isinstance(payload, dict):
        raise ServiceUnavailableError(
            f"Weather provider '{provider}' returned an unexpected response shape."
        )
    return payload


def _fetch_open_meteo(lat, lng):
    url = OPEN_METEO_URL.format(lat=lat, lng=lng)
    data = _http_get_json(url, "open-meteo")
    try:
        current_raw = data["current"]
        daily_raw = data["daily"]
        days = list(daily_raw["time"])
        daily = []
        for i, day in enumerate(days):
            code = daily_raw["weather_code"][i]
            daily.append({
                "date": day,
                "temp_max_c": daily_raw["temperature_2m_max"][i],
                "temp_min_c": daily_raw["temperature_2m_min"][i],
                "precip_mm": daily_raw["precipitation_sum"][i],
                "weather_code": code,
                "weather_text": weather_text_for_code(code),
            })
        code = current_raw["weather_code"]
        current = {
            "temp_c": current_raw["temperature_2m"],
            "humidity_pct": current_raw["relative_humidity_2m"],
            "precip_mm": current_raw["precipitation"],
            "wind_kmh": current_raw["wind_speed_10m"],
            "weather_code": code,
            "weather_text": weather_text_for_code(code),
        }
    except (KeyError, IndexError, TypeError) as exc:
        raise ServiceUnavailableError(
            f"Could not parse the open-meteo weather response (missing {exc})."
        ) from exc
    return {"current": current, "daily": daily, "unit_hint": {"temp": "C", "precip": "mm", "wind": "km/h"}}


def _fetch_openweathermap(lat, lng):
    api_key = settings.WEATHER_API_KEY
    current_data = _http_get_json(OWM_CURRENT_URL.format(lat=lat, lng=lng, key=api_key), "openweathermap")
    forecast_data = _http_get_json(OWM_FORECAST_URL.format(lat=lat, lng=lng, key=api_key), "openweathermap")
    try:
        weather = current_data["weather"][0]
        current = {
            "temp_c": current_data["main"]["temp"],
            "humidity_pct": current_data["main"].get("humidity"),
            "precip_mm": current_data.get("rain", {}).get("3h", 0.0)
            if isinstance(current_data.get("rain"), dict) else 0.0,
            "wind_kmh": round(current_data["wind"].get("speed", 0) * 3.6, 1),
            "weather_code": weather.get("id"),
            "weather_text": OWM_CODE_MAP.get(weather.get("main"), weather.get("description", "Unknown conditions")),
        }
        buckets = {}
        for slot in forecast_data["list"]:
            day = slot["dt_txt"][:10]
            entry = buckets.setdefault(day, {"date": day, "temps": [], "min_temps": [], "precip": 0.0, "main": None})
            entry["temps"].append(slot["main"]["temp_max"])
            entry["min_temps"].append(slot["main"]["temp_min"])
            entry["precip"] += float(slot.get("rain", {}).get("3h", 0.0) or 0.0)
            entry["main"] = slot["weather"][0]["main"]
        daily = []
        for day in sorted(buckets):
            entry = buckets[day]
            daily.append({
                "date": day,
                "temp_max_c": max(entry["temps"]),
                "temp_min_c": min(entry["min_temps"]),
                "precip_mm": round(entry["precip"], 1),
                "weather_code": None,
                "weather_text": OWM_CODE_MAP.get(entry["main"], "Unknown conditions"),
            })
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ServiceUnavailableError(
            f"Could not parse the openweathermap response (missing {exc})."
        ) from exc
    return {"current": current, "daily": daily, "unit_hint": {"temp": "C", "precip": "mm", "wind": "km/h"}}


def fetch_weather(lat, lng):
    """Return {'current': {...}, 'daily': [...]} from the configured provider."""
    provider = (settings.WEATHER_PROVIDER or "open-meteo").lower()
    if provider == "openweathermap" and settings.WEATHER_API_KEY:
        return _fetch_openweathermap(lat, lng)
    return _fetch_open_meteo(lat, lng)


def get_weather_for_farm(farm):
    """Return (WeatherRecord, from_cache). Cached records <30 min old avoid refetching."""
    cached = WeatherRecord.objects.filter(
        farm=farm,
        fetched_at__gte=timezone.now() - timedelta(minutes=CACHE_MINUTES),
    ).order_by("-fetched_at").first()
    if cached is not None:
        return cached, True
    if farm.latitude is None or farm.longitude is None:
        raise ServiceUnavailableError(
            "This farm has no coordinates. Add latitude/longitude to the farm record "
            "so weather can be fetched for its actual location."
        )
    data = fetch_weather(float(farm.latitude), float(farm.longitude))
    record = WeatherRecord.objects.create(
        farm=farm,
        latitude=farm.latitude,
        longitude=farm.longitude,
        current=data["current"],
        daily=data["daily"],
        fetched_at=timezone.now(),
    )
    return record, False


# ---- alert generation -------------------------------------------------------

def _as_float(value):
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def _checks_for_record(record):
    """Yield (alert_type, severity, message) triggered by one cached record."""
    daily = record.daily if isinstance(record.daily, list) else []
    max_precip, max_temp, min_temp = None, None, None
    for day in daily:
        if not isinstance(day, dict):
            continue
        precip = _as_float(day.get("precip_mm"))
        tmax = _as_float(day.get("temp_max_c"))
        tmin = _as_float(day.get("temp_min_c"))
        if precip is not None:
            max_precip = precip if max_precip is None else max(max_precip, precip)
        if tmax is not None:
            max_temp = tmax if max_temp is None else max(max_temp, tmax)
        if tmin is not None:
            min_temp = tmin if min_temp is None else min(min_temp, tmin)

    if max_precip is not None and max_precip >= 30:
        severity = "high" if max_precip >= 60 else "medium"
        yield (
            WeatherAlert.AlertType.HEAVY_RAIN, severity,
            f"Heavy rain expected: up to {max_precip:.0f} mm in one day in the latest forecast. "
            f"Consider clearing drains and postponing pesticide application.",
        )
    if max_temp is not None and max_temp >= 40:
        severity = "high" if max_temp >= 45 else "medium"
        yield (
            WeatherAlert.AlertType.HEAT, severity,
            f"Heat risk: forecast daytime high around {max_temp:.0f}°C. "
            f"Irrigate early morning or evening and shade nursery seedlings.",
        )
    if min_temp is not None and min_temp <= 4:
        severity = "high" if min_temp <= 2 else "medium"
        yield (
            WeatherAlert.AlertType.FROST, severity,
            f"Frost risk: forecast night low around {min_temp:.0f}°C. "
            f"Light irrigation in the evening or cover sensitive crops overnight.",
        )
    current = record.current if isinstance(record.current, dict) else {}
    wind = _as_float(current.get("wind_kmh"))
    if wind is not None and wind >= 40:
        severity = "high" if wind >= 60 else "medium"
        yield (
            WeatherAlert.AlertType.WIND, severity,
            f"Strong wind expected: about {wind:.0f} km/h in the latest reading. "
            f"Avoid spraying and secure structures.",
        )


def evaluate_alerts_for_record(record):
    """Create WeatherAlert rows for one cached record. Dedup: (farm, type, day).

    Returns the list of newly created alerts. notify() never raises.
    """
    from notifications.services import notify

    today = timezone.localdate()
    created = []
    for alert_type, severity, message in _checks_for_record(record):
        try:
            with transaction.atomic():
                alert, made = WeatherAlert.objects.get_or_create(
                    farm=record.farm,
                    alert_type=alert_type,
                    date_bucket=today,
                    defaults={
                        "farmer": record.farm.owner,
                        "severity": severity,
                        "message": f"{message} Source: {DISCLAIMER}.",
                        "source": DISCLAIMER,
                    },
                )
                if made:
                    created.append(alert)
        except IntegrityError:
            # concurrent generation for the same farm/type/day - dedupe silently
            continue
    for alert in created:
        notify(
            alert.farmer,
            title=f"Weather alert: {alert.get_alert_type_display()}",
            message=alert.message,
            category="weather",
        )
    return created


def maybe_evaluate_alerts(record):
    """Best-effort auto evaluation when the last one is older than 1 hour."""
    try:
        stale = (
            record.alerts_evaluated_at is None
            or record.alerts_evaluated_at < timezone.now() - timedelta(hours=ALERT_EVAL_HOURS)
        )
        if not stale:
            return []
        created = evaluate_alerts_for_record(record)
        record.alerts_evaluated_at = timezone.now()
        record.save(update_fields=["alerts_evaluated_at", "updated_at"])
        return created
    except Exception:  # pragma: no cover - auto hook must never break the fetch response
        logger.exception("Weather alert auto-evaluation failed for record %s", record.pk)
        return []
