"""Rule-based irrigation recommendation engine.

Inputs used, in order of honesty:
  1. the farmer's own IrrigationSchedule (frequency + method) - always required
  2. farm soil type (clay-family holds water -> less often; sandy family -> more often)
  3. crop growth stage from days-since-planting (when a crop with planted_date is linked)
  4. the latest CACHED weather record for the farm when it is fresher than 48h
     (queried via apps.get_model so this module never imports the weather app at import time)

We never claim precise litres unless the farmer supplied them in `amount_note`.
"""
from datetime import timedelta

from django.apps import apps
from django.utils import timezone

WATER_HOLDING_SOILS = {"clay", "black", "alluvial"}
FAST_DRAINING_SOILS = {"sandy", "red", "laterite"}
EFFICIENT_METHODS = {"drip", "sprinkler"}
RAIN_RELIANT_METHODS = {"rainfed", "canal", "river"}
WEATHER_FRESHNESS_HOURS = 48
SKIP_RAIN_MM = 10  # forecast rain at/above this within the cached window -> skip-day guidance


def _crop_stage(crop):
    if crop is None:
        return None, None
    if crop.planted_date is None:
        return None, "linked crop has no planting date"
    days = (timezone.localdate() - crop.planted_date).days
    if days < 0:
        return None, "crop is only planned, not planted yet"
    if days <= 30:
        return days, "establishment (first ~30 days): keep top soil moist, light frequent water"
    if days <= 90:
        return days, "vegetative stage: steady deep watering supports canopy growth"
    return days, "reproductive/late stage: avoid stress at flowering and grain fill"


def _soil_adjustment(soil_type):
    if soil_type in WATER_HOLDING_SOILS:
        return 2, f"{soil_type} soil holds moisture longer, so the interval is stretched"
    if soil_type in FAST_DRAINING_SOILS:
        return -1, f"{soil_type} soil drains fast, so the interval is tightened"
    return 0, f"{soil_type} soil is treated as neutral for scheduling"


def _fresh_weather_for_farm(farm):
    """Latest cached WeatherRecord for the farm, only if fetched within 48h."""
    WeatherRecord = apps.get_model("weather", "WeatherRecord")
    return WeatherRecord.objects.filter(
        farm=farm,
        fetched_at__gte=timezone.now() - timedelta(hours=WEATHER_FRESHNESS_HOURS),
    ).order_by("-fetched_at").first()


def _forecast_rain_mm(record):
    """Max forecast precipitation (mm) across the cached daily entries."""
    best = None
    for day in record.daily or [] if isinstance(record.daily, list) else []:
        if not isinstance(day, dict):
            continue
        value = day.get("precip_mm")
        if value is None:
            value = day.get("precipitation_sum")
        try:
            value = None if value is None else float(value)
        except (TypeError, ValueError):
            value = None
        if value is not None:
            best = value if best is None else max(best, value)
    return best


def recommend_for_user(user, farm=None):
    """List of per-schedule suggestions with explicit assumptions."""
    from irrigation.models import IrrigationSchedule

    qs = IrrigationSchedule.objects.filter(
        farmer=user, active=True).select_related("farm", "crop")
    if farm is not None:
        qs = qs.filter(farm=farm)

    recommendations = []
    for schedule in qs:
        reasons = []
        stage_days, stage_text = _crop_stage(schedule.crop)
        if stage_text:
            reasons.append(f"Crop stage: {stage_text}.")

        soil_adj, soil_reason = _soil_adjustment(schedule.farm.soil_type)
        reasons.append(f"Soil: {soil_reason}.")
        adjusted = max(1, min(60, schedule.frequency_days + soil_adj))

        if schedule.method in EFFICIENT_METHODS:
            reasons.append(f"Method: {schedule.method} applies water directly to the root zone; "
                           f"short runs at the scheduled interval usually suffice.")
        elif schedule.method in RAIN_RELIANT_METHODS:
            reasons.append(f"Method: {schedule.method} supply depends on source availability - "
                           f"confirm water is actually available before each due date.")

        suggestion_parts = [
            f"Irrigate {schedule.farm.name}"
            + (f" ({schedule.crop.crop_name})" if schedule.crop else "")
            + f" about every {adjusted} days (your schedule says {schedule.frequency_days})."
        ]

        record = _fresh_weather_for_farm(schedule.farm)
        rain = _forecast_rain_mm(record) if record is not None else None
        if record is not None and rain is not None and rain >= SKIP_RAIN_MM:
            suggestion_parts.append(
                f"The cached forecast shows around {rain:.0f} mm of rain - consider skipping the "
                f"next due irrigation and checking soil moisture before resuming.")
            reasons.append(f"Weather: cached record fetched {record.fetched_at:%Y-%m-%d %H:%M}, "
                           f"rain {rain:.0f} mm.")
        elif record is not None:
            reasons.append("Weather: cached record is fresh but shows little rain; no skip advised.")
        else:
            reasons.append("Weather: no cached forecast within 48h - scheduling is based on "
                           "soil and crop inputs only.")

        if not schedule.amount_note:
            reasons.append("Amount: no volume recorded by the farmer, so no litres are claimed - "
                           "water to wet the root zone and verify by hand feel.")

        assumptions = " ".join(reasons)
        suggestions_text = " ".join(suggestion_parts)
        # persist the assumptions on the schedule so the farmer can audit them later
        if schedule.assumptions != assumptions:
            schedule.assumptions = assumptions
            schedule.save(update_fields=["assumptions", "updated_at"])
        recommendations.append({
            "farm": schedule.farm_id,
            "farm_name": schedule.farm.name,
            "crop": schedule.crop_id,
            "crop_name": schedule.crop.crop_name if schedule.crop else None,
            "schedule": schedule.id,
            "suggestion": suggestions_text,
            "frequency_days": adjusted,
            "assumptions": assumptions,
            "skip_next_irrigation": bool(record is not None and rain is not None
                                         and rain >= SKIP_RAIN_MM),
        })
    return recommendations
