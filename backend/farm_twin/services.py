"""Smart Farm Digital Twin - a visual read model over the rows this farmer already has.

The twin is deliberately *derived*, never stored: there is no model and no migration here, so
what you see is always this account's current `Farm`, `Crop`, `SoilTest`, `FarmTask`,
`IrrigationSchedule`, `Transaction`, `Prediction`, `CropObservation`, `ProduceBatch` and
`WeatherRecord` rows. Delete a crop and its tile disappears on the next request.

Three honesty rules govern the picture:

1. **A tile is a crop record, not a surveyed field.** The twin holds no boundary survey, no GPS
   polygon and no sensor overlay, so the tiles are laid out from the areas farmers actually typed
   into the crop form (area-proportional rectangles, sizes comparable only inside one unit). The
   payload says this in `basis`, and `limitations` lists each capability that is *not* connected
   instead of drawing a pretend boundary or a pretend satellite image.
2. **Missing data is shown as missing.** A plot with no area, no planting date or no soil test
   keeps its tile grey and reports which record is absent; nothing is back-filled with a default.
3. **Nothing here is a diagnosis or a forecast.** Health tiles quote saved `Prediction` and
   `CropObservation` rows; weather quotes the cached `WeatherRecord` and says its age. When the
   cache is older than the planner's documented freshness window the twin reports it as stale.

Suggested actions come from `action_planner.services.plan()`, which is read-only, so opening a
tile cannot mutate the plan.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone

#: Canvas in abstract units; the frontend renders it as a responsive SVG viewBox.
CANVAS_WIDTH = 100.0
CANVAS_HEIGHT = 62.0
TILE_GAP = 1.2

#: Only units with a single legal definition are converted; regional units are reported as-is.
UNIT_TO_HECTARES = {
    "hectare": 1.0,
    "acre": 0.404686,
    "guntha": 0.0025,
    "cent": 0.00404686,
    "ground": 0.0222966,
}
REGIONAL_UNITS = {"bigha": "Bigha is a regional unit with no single size, so it is not converted."}

TASK_RECENT_DAYS = 60
HISTORY_YEARS = 3
FINANCE_WINDOW_DAYS = 730   # same look-back the planner uses for its own cost bands

#: Capabilities the product brief asks about that this build does not have. Rendered as a
#: visible "not connected" list rather than a fake visual.
LIMITATIONS = [
    {
        "capability": "Surveyed field boundaries",
        "state": "not_available",
        "what_we_show_instead": "Rectangles sized from the area you recorded for each crop.",
        "how_to_get_it": "A land survey or a GPS walk of each plot; AgriSathi stores no polygons.",
    },
    {
        "capability": "Soil or moisture sensors on the map",
        "state": "not_available",
        "what_we_show_instead": "Soil tests you typed in, with their test date and age.",
        "how_to_get_it": "Registered devices post readings under Irrigation -> Devices, but the "
                         "twin does not read those rows or draw them per plot yet.",
    },
    {
        "capability": "Satellite or drone imagery",
        "state": "not_available",
        "what_we_show_instead": "A schematic layout only - no imagery is fetched or claimed.",
        "how_to_get_it": "No imagery provider is configured, so the twin draws no NDVI or crop-cut.",
    },
    {
        "capability": "Weather station at this farm",
        "state": "partial",
        "what_we_show_instead": "The cached forecast for the farm's coordinates, with its fetch age.",
        "how_to_get_it": "Open the weather page to refresh the cache; the twin never invents a reading.",
    },
    {
        "capability": "Per-plot soil testing",
        "state": "not_available",
        "what_we_show_instead": "Soil tests are stored against the farm, so every tile shows the "
                                "same farm-level test and says so.",
        "how_to_get_it": "A plot entity with its own test link would be needed; crops are the closest "
                         "unit today.",
    },
]


def _jsonable(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _num(value):
    return None if value is None else float(value)


def _text(value):
    return "" if value is None else str(value)


def to_hectares(area, unit):
    """Return ``(hectares or None, note)`` - honest about units the app cannot convert."""
    if area in (None, ""):
        return None, "No area recorded for this plot."
    try:
        value = Decimal(str(area))
    except Exception:
        return None, "The recorded area is not a number."
    if value <= 0:
        return None, "The recorded area is zero or negative."
    key = (unit or "").strip().lower()
    if key in REGIONAL_UNITS:
        return None, f"{REGIONAL_UNITS[key]} Shown as {value} {unit}."
    factor = UNIT_TO_HECTARES.get(key)
    if factor is None:
        return None, f"Unknown area unit '{unit or 'blank'}', so no conversion is shown."
    return float(value * Decimal(str(factor))), ""


# --------------------------------------------------------------------------- tile layout


def _weights(rows):
    """Weight per tile so rectangle *area* is proportional to recorded area.

    Plots with no recorded area (or an unconvertible unit) get the mean weight of the plots that
    do have one, and carry `area_is_placeholder: true` so the UI can grey them out.
    """
    usable = [r["weight_ha"] for r in rows if r["weight_ha"] is not None]
    fallback = sum(usable) / len(usable) if usable else 1.0
    for row in rows:
        if row["weight_ha"] is None:
            row["weight"] = fallback
            row["area_is_placeholder"] = True
        else:
            row["weight"] = row["weight_ha"]
            row["area_is_placeholder"] = False
    total = sum(r["weight"] for r in rows) or 1.0
    return total


def layout_tiles(rows):
    """Recursive slice-and-dice treemap: every rectangle's area is that plot's share of the area
    you recorded, and the cut direction alternates so tiles stay near square instead of strips.

    The largest plot goes first. Each cut splits a region into two groups whose recorded areas are
    as close to half each as the descending order allows, then cuts each group the other way.
    Positions are packing order, not geography, and `layout.basis` says so.
    """
    if not rows:
        return []
    total = _weights(rows)
    ordered = sorted(rows, key=lambda r: -r["weight"])
    _cut(ordered, 0.0, 0.0, CANVAS_WIDTH, CANVAS_HEIGHT, True)
    for row in ordered:
        row["area_share"] = round(row["weight"] / total, 4)
    return ordered


def _cut(group, x, y, width, height, vertical):
    if not group:
        return
    if len(group) == 1:
        group[0]["tile"] = {"x": round(x, 3), "y": round(y, 3),
                            "w": round(width, 3), "h": round(height, 3)}
        return
    weight = sum(row["weight"] for row in group)
    half, running, split = weight / 2.0, 0.0, len(group) - 1
    for index, row in enumerate(group[:-1]):
        running += row["weight"]
        if running >= half:
            split = index + 1
            break
    left, right = group[:split], group[split:]
    left_share = sum(row["weight"] for row in left) / weight

    if vertical:
        cut = width * left_share
        _cut(left, x, y, cut - TILE_GAP / 2, height, False)
        _cut(right, x + cut + TILE_GAP / 2, y, width - cut - TILE_GAP / 2, height, False)
    else:
        cut = height * left_share
        _cut(left, x, y, width, cut - TILE_GAP / 2, True)
        _cut(right, x, y + cut + TILE_GAP / 2, width, height - cut - TILE_GAP / 2, True)


# ------------------------------------------------------------------------------- sources


def _crops_for_farm(farm):
    from crops.models import Crop

    return list(Crop.objects.filter(farm=farm).order_by("-status", "-created_at"))


def _weather_block(farm, today):
    from action_planner import services as planner

    payload, gap = planner.weather_snapshot(farm, today)
    record = payload or {}
    alerts = record.get("alerts") or []
    return {
        "has_data": record.get("record_id") is not None,
        "is_fresh": bool(record.get("is_fresh")),
        "fetched_at": _jsonable(record.get("fetched_at")),
        "age_hours": record.get("age_hours"),
        "current": record.get("current") or {},
        "forecast": record.get("daily") or [],
        "alerts": [
            {
                "id": alert.pk,
                "alert_type": alert.alert_type,
                "severity": alert.severity,
                "message": alert.message,
                "source": alert.source,
                "date_bucket": _jsonable(alert.date_bucket),
            }
            for alert in alerts
        ],
        "note": ("" if record.get("is_fresh") else
                 "No fresh forecast for this farm, so the twin shows no weather on the map. "
                 + _text((gap or {}).get("detail"))),
    }, gap


def _soil_block(farm, today):
    from action_planner import services as planner
    from soil.models import SoilTest

    payload, gap = planner.soil_snapshot(farm, today)
    history = list(SoilTest.objects.filter(farm=farm).order_by("-test_date")[:8])
    return {
        "latest": None if payload is None else {
            "test_id": payload["test_id"],
            "test_date": _jsonable(payload["test_date"]),
            "age_days": payload["age_days"],
            "state": payload["state"],
            "lab_name": payload["lab_name"],
            "values": {key: _num(value) for key, value in (payload["values"] or {}).items()},
            "ratings": payload["ratings"],
        },
        "history": [
            {"test_id": test.pk, "test_date": _jsonable(test.test_date),
             "ph": _num(test.ph), "nitrogen": _num(test.nitrogen),
             "phosphorus": _num(test.phosphorus), "potassium": _num(test.potassium),
             "lab_name": test.lab_name}
            for test in history
        ],
        "plot_level_tests": False,
        "note": ("Soil tests in AgriSathi are stored against the farm, not a plot, so every tile "
                 "shows the same farm-level test." if payload else
                 "No soil test is on record for this farm."),
    }, gap


def _irrigation_block(farm):
    from irrigation.models import IrrigationSchedule

    rows = list(IrrigationSchedule.objects.filter(farm=farm, active=True)
                .order_by("next_due_date")[:10])
    if not rows:
        return {"schedules": [], "note": "No active irrigation schedule is saved for this farm."}
    return {
        "schedules": [
            {
                "id": schedule.pk,
                "crop_id": schedule.crop_id,
                "method": schedule.method,
                "method_label": schedule.get_method_display(),
                "frequency_days": schedule.frequency_days,
                "next_due_date": _jsonable(schedule.next_due_date),
                "due_in_days": (schedule.next_due_date - timezone.localdate()).days,
                "amount_note": schedule.amount_note,
                "assumptions": schedule.assumptions,
            }
            for schedule in rows
        ],
        "note": "",
    }


def _task_block(user, farm):
    from calendar_tasks.models import FarmTask

    today = timezone.localdate()
    overdue = Q(status__in=[FarmTask.Status.PENDING, FarmTask.Status.IN_PROGRESS],
                due_date__lt=today)
    open_q = Q(status__in=[FarmTask.Status.PENDING, FarmTask.Status.IN_PROGRESS])
    recent_done = Q(status=FarmTask.Status.COMPLETED,
                    completed_at__gte=timezone.now() - timedelta(days=TASK_RECENT_DAYS))

    per_crop = {
        row["crop_id"]: row
        for row in FarmTask.objects.filter(farmer=user, farm=farm, crop_id__isnull=False)
        .values("crop_id")
        .annotate(open=Count("id", filter=open_q),
                  overdue=Count("id", filter=overdue),
                  done=Count("id", filter=recent_done))
    }

    def counts_for(crop_id):
        if crop_id:
            row = per_crop.get(crop_id)
            return {"open": row["open"] if row else 0,
                    "overdue": row["overdue"] if row else 0,
                    "completed_recent": row["done"] if row else 0}
        agg = (FarmTask.objects.filter(farmer=user, farm=farm)
               .aggregate(open=Count("id", filter=open_q), overdue=Count("id", filter=overdue),
                          done=Count("id", filter=recent_done)))
        return {"open": agg["open"], "overdue": agg["overdue"], "completed_recent": agg["done"]}

    upcoming = list(FarmTask.objects.filter(farmer=user, farm=farm, status__in=[
        FarmTask.Status.PENDING, FarmTask.Status.IN_PROGRESS]).order_by("due_date")
        .annotate(planner_links=Count("source_action"))[:12])
    return counts_for, {
        "upcoming": [
            {
                "id": task.pk, "title": task.title, "crop_id": task.crop_id,
                "due_date": _jsonable(task.due_date), "status": task.status,
                "status_label": task.get_status_display(), "priority": task.priority,
                "task_type": task.task_type,
                "from_planner": task.planner_links > 0,
                "overdue": task.due_date < today,
            }
            for task in upcoming
        ],
        "window_days": TASK_RECENT_DAYS,
    }


def _health_block(user, farm, crop_name):
    """Saved crop-health rows that name this crop - quoted, never interpreted."""
    out = {"predictions": [], "observations": [], "note": ""}
    try:
        from disease_detection.models import Prediction

        rows = list(Prediction.objects.filter(farmer=user, crop_hint__iexact=crop_name)
                    .order_by("-created_at")[:5])
        out["predictions"] = [
            {
                "id": row.pk, "disease_name": row.disease_name, "confidence": _num(row.confidence),
                "status": row.status, "status_label": row.get_status_display(),
                "image_url": row.image.name if row.image else "",
                "on": _jsonable(row.created_at),
            }
            for row in rows
        ]
    except Exception:  # optional sibling app may be missing its table
        out["predictions"] = []

    try:
        from field_operations.models import CropObservation

        rows = list(CropObservation.objects.filter(farm=farm, crop__iexact=crop_name)
                    .order_by("-observed_on")[:5])
        out["observations"] = [
            {
                "id": row.pk, "observation_type": row.observation_type,
                "severity": row.severity, "notes": row.notes,
                "observed_on": _jsonable(row.observed_on),
                "follow_up_required": row.follow_up_required,
                "recorded_by": row.recorded_by.username,
            }
            for row in rows
        ]
    except Exception:
        out["observations"] = []

    if not out["predictions"] and not out["observations"]:
        out["note"] = (f"No disease analysis or field observation is saved for {crop_name}. "
                       "The tile shows no health flag rather than inventing one.")
    elif out["predictions"]:
        out["note"] = ("Image-analysis rows are matched to this plot by the crop name you typed, "
                       "not by a plot id, so treat them as the same crop only if you entered it "
                       "consistently.")
    return out


def _finance_block(user, farm, crop):
    from farm_finance.models import Transaction

    since = timezone.localdate() - timedelta(days=FINANCE_WINDOW_DAYS)
    base = Transaction.objects.filter(farmer=user, farm=farm)
    if crop is not None:
        base = base.filter(Q(crop=crop) | Q(crop__isnull=True))
        scope = (f"this plot plus the {farm.name} rows not tied to a plot "
                 f"(last {FINANCE_WINDOW_DAYS} days)")
    else:
        scope = f"this farm (last {FINANCE_WINDOW_DAYS} days)"
    expenses = list(base.filter(type=Transaction.Type.EXPENSE, date__gte=since)
                    .values("category").annotate(total=Sum("amount"), rows=Count("id"))
                    .order_by("-total")[:8])
    totals = base.filter(date__gte=since).values("type").annotate(
        total=Sum("amount"), rows=Count("id"))
    by_type = {row["type"]: row for row in totals}
    expense_sum = sum(_num(row["total"]) or 0.0 for row in expenses)
    return {
        "window_days": FINANCE_WINDOW_DAYS,
        "scope": scope,
        "expense_total": round(expense_sum, 2),
        "income_total": _num(by_type.get(Transaction.Type.INCOME, {}).get("total")),
        "expense_rows": int(by_type.get(Transaction.Type.EXPENSE, {}).get("rows") or 0),
        "by_category": [
            {"category": row["category"],
             "label": Transaction.EXPENSE_CATEGORIES.get(row["category"], row["category"]),
             "total": _num(row["total"]), "rows": row["rows"]}
            for row in expenses
        ],
        "note": ("" if expense_sum else
                 "No expense has been recorded against this scope, so the twin shows no cost."),
    }


def _plot_expenses(user, farm):
    """Recorded expenses already tied to a crop row. Farm-wide costs stay farm-wide."""
    from farm_finance.models import Transaction

    rows = (Transaction.objects.filter(farmer=user, farm=farm, type=Transaction.Type.EXPENSE,
                                       crop_id__isnull=False)
            .values("crop_id").annotate(total=Sum("amount")))
    return {row["crop_id"]: _num(row["total"]) for row in rows}


def _plot_health(user, farm):
    """Saved crop-health rows counted per crop name, matched the same way the detail view does."""
    counts = {}

    def bump(name, key):
        clean = _text(name).strip().lower()
        if not clean:
            return
        entry = counts.setdefault(clean, {"predictions": 0, "observations": 0,
                                          "high_severity": 0})
        entry[key] += 1

    try:
        from disease_detection.models import Prediction

        for name in Prediction.objects.filter(farmer=user).exclude(crop_hint="").values_list(
                "crop_hint", flat=True):
            bump(name, "predictions")
    except Exception:
        pass
    try:
        from field_operations.models import CropObservation

        for name, severity in CropObservation.objects.filter(farm=farm).values_list(
                "crop", "severity"):
            bump(name, "observations")
            if severity == "high":
                clean = _text(name).strip().lower()
                entry = counts.get(clean)
                if entry is not None:
                    entry["high_severity"] += 1
    except Exception:
        pass
    return counts


def _trace_block(farm, crop_name):
    try:
        from traceability.models import ProduceBatch
    except Exception:
        return {"batches": [], "note": ""}
    rows = list(ProduceBatch.objects.filter(farm=farm, crop_name__iexact=crop_name)
                .order_by("-harvest_date")[:5])
    return {
        "batches": [
            {"id": row.pk, "public_code": row.public_code, "status": row.status,
             "quantity_quintal": _num(row.quantity_quintal),
             "harvest_date": _jsonable(row.harvest_date), "grade": row.get_grade_display()}
            for row in rows
        ],
        "note": "" if rows else "No produce lot has been created from this crop yet.",
    }


# ------------------------------------------------------------------------------- assembly


def _farm_completeness(crops, farm, soil_latest, weather):
    """Farm-level completeness: which of this farm's own rows are still blank, and how many the
    twin actually checks, so the page can show a real score instead of a decorative one."""
    open_crops = [crop for crop in crops
                  if crop.status in (crop.Status.ACTIVE, crop.Status.PLANNED)]
    missing = []
    checks = 0
    for field, label in (("planted_date", "sowing date"), ("expected_harvest_date",
                                                          "expected harvest date"),
                         ("area", "plot area"), ("variety", "variety")):
        if not open_crops:
            continue
        checks += 1
        count = sum(1 for crop in open_crops if getattr(crop, field) in (None, ""))
        if count:
            missing.append({
                "field": field, "count": count, "of": len(open_crops),
                "label": f"{label} missing on {count} of {len(open_crops)} open plots",
                "link": "/crops"})
    checks += 3
    if soil_latest is None:
        missing.append({"field": "soil_test", "count": 1, "of": 1,
                        "label": "no soil test saved for this farm", "link": "/soil"})
    if not weather.get("is_fresh"):
        missing.append({"field": "weather", "count": 1, "of": 1,
                        "label": "no fresh forecast cached for this farm", "link": "/weather"})
    if farm.latitude is None or farm.longitude is None:
        missing.append({"field": "coordinates", "count": 1, "of": 1,
                        "label": "no coordinates on the farm record", "link": "/farms"})
    return {"missing": missing, "checks": checks,
            "filled": checks - len(missing),
            "percent": round(100.0 * (checks - len(missing)) / checks) if checks else 0}


def _completeness(crop, farm, soil_payload, weather_payload):
    """Record-completeness indicator: the fields a farmer has actually filled in."""
    missing = []
    if crop is not None:
        if crop.planted_date is None:
            missing.append({"field": "planted_date", "label": "Sowing date", "link": "/crops"})
        if crop.expected_harvest_date is None:
            missing.append({"field": "expected_harvest_date", "label": "Expected harvest date",
                            "link": "/crops"})
        if crop.area in (None, ""):
            missing.append({"field": "area", "label": "Plot area", "link": "/crops"})
        if not crop.variety:
            missing.append({"field": "variety", "label": "Variety", "link": "/crops"})
    if soil_payload is None:
        missing.append({"field": "soil_test", "label": "Soil test for this farm", "link": "/soil"})
    if not (weather_payload or {}).get("is_fresh"):
        missing.append({"field": "weather", "label": "Fresh cached forecast", "link": "/weather"})
    if not (farm.latitude is not None and farm.longitude is not None):
        missing.append({"field": "coordinates", "label": "Farm coordinates", "link": "/farms"})
    return missing


def _plot_row(crop, farm, today, counts_for):
    from action_planner import services as planner

    hectares, unit_note = to_hectares(crop.area, crop.area_unit or farm.area_unit)
    closed = crop.status in (crop.Status.HARVESTED, crop.Status.CANCELLED)
    stage = None if closed else planner.crop_stage(crop, today)
    if closed:
        stage_note = (f"This crop record is {crop.get_status_display().lower()}, so no growth "
                      "window is tracked - only what you recorded on it.")
    elif stage is None:
        stage_note = ("No sowing or expected harvest date is recorded, so the twin shows no growth "
                      "stage for this plot.")
    else:
        stage_note = stage.get("basis", "")
    row = {
        "id": crop.pk,
        "kind": "crop_record",
        "label": crop.crop_name,
        "title": f"{crop.crop_name}{(' - ' + crop.variety) if crop.variety else ''}",
        "crop_name": crop.crop_name,
        "variety": crop.variety,
        "season": crop.season,
        "season_label": crop.get_season_display(),
        "status": crop.status,
        "status_label": crop.get_status_display(),
        "planted_date": _jsonable(crop.planted_date),
        "expected_harvest_date": _jsonable(crop.expected_harvest_date),
        "harvested_date": _jsonable(crop.harvested_date),
        "area": _num(crop.area),
        "area_unit": crop.area_unit or farm.area_unit,
        "area_hectares": hectares,
        "area_note": unit_note,
        "weight_ha": hectares if hectares else None,
        "area_is_placeholder": False,
        "stage": None if stage is None else {
            "stage": stage.get("stage"),
            "label": stage.get("label"),
            "progress_fraction": stage.get("progress_fraction"),
            "days_since_planting": stage.get("days_since_planting"),
            "days_to_expected_harvest": stage.get("days_to_expected_harvest"),
            "basis": stage.get("basis"),
        },
        "days_since_planting": (None if crop.planted_date is None
                                else (today - crop.planted_date).days),
        "days_to_harvest": (None if crop.expected_harvest_date is None
                            else (crop.expected_harvest_date - today).days),
        "stage_note": stage_note,
        "tasks": counts_for(crop.pk),
        "flag": _flag_for(crop, stage),
        "flag_note": "",
        "created_at": _jsonable(crop.created_at),
    }
    return row


def _flag_for(crop, stage):
    """A colour for the tile, and the row that justifies it - never a status nobody recorded."""
    if crop.status == crop.Status.HARVESTED:
        return "harvested"
    if crop.status == crop.Status.CANCELLED:
        return "cancelled"
    if crop.status == crop.Status.PLANNED:
        return "planned"
    if crop.planted_date is None and crop.expected_harvest_date is None:
        return "unknown"
    if stage and stage.get("stage") is None:
        return "unknown"
    if stage and (stage.get("days_to_expected_harvest") or 0) < 0:
        return "past_window"
    if stage:
        return stage["stage"]
    return "unknown"


FLAG_LABELS = {
    "establishment": "Establishment", "vegetative": "Vegetative",
    "reproductive": "Flowering", "pre_harvest": "Pre-harvest",
    "planned": "Planned, not sown", "harvested": "Harvested", "cancelled": "Cancelled",
    "past_window": "Past its own harvest date", "unknown": "Dates not recorded",
}


def _area_reconciliation(rows, farm, farm_area_ha, crop_area_ha):
    """Say plainly how the plot areas add up against the area saved on the farm record."""
    if farm_area_ha is None:
        return (f"The farm record has no usable area ({_text(farm.area)} {farm.area_unit}), "
                "so the plot tiles are sized against each other only.")
    if crop_area_ha > farm_area_ha * 1.02:
        return (f"The {len(rows)} crop plot{'s' if len(rows) != 1 else ''} on record total "
                f"{round(crop_area_ha, 3)} ha, above the {farm.area} {farm.area_unit} "
                f"({round(farm_area_ha, 3)} ha) saved on the farm itself. One of those numbers "
                "needs correcting - the twin reports the mismatch instead of hiding it.")
    if not rows:
        return "No crop record carries an area yet, so the twin has nothing to size."
    return (f"Plot areas total {round(crop_area_ha, 3)} ha of the {round(farm_area_ha, 3)} ha "
            "recorded for the farm.")


def _farm_payload(user, farm, today):
    from action_planner import services as planner

    crops = _crops_for_farm(farm)
    weather, weather_gap = _weather_block(farm, today)
    soil, soil_gap = _soil_block(farm, today)
    counts_for, task_meta = _task_block(user, farm)

    rows = [_plot_row(crop, farm, today, counts_for) for crop in crops]
    layout_tiles(rows)
    expenses = _plot_expenses(user, farm)
    health = _plot_health(user, farm)
    empty_health = {"predictions": 0, "observations": 0, "high_severity": 0}
    for row in rows:
        row["cost_total"] = expenses.get(row["id"])
        row["cost_note"] = ("Only expenses tied to this crop row; farm-wide costs are not "
                            "split across plots." if expenses.get(row["id"]) else
                            "No expense is recorded against this plot.")
        row["health"] = health.get(row["crop_name"].strip().lower(), dict(empty_health))
        row["tile_note"] = ("Sized from the area you recorded"
                            if not row["area_is_placeholder"]
                            else "Placeholder size - no area recorded for this crop")
        stage_label = (row["stage"] or {}).get("label") or FLAG_LABELS.get(row["flag"], "")
        row["stage_label"] = stage_label
        row["flag_label"] = FLAG_LABELS.get(row["flag"], row["flag"].replace("_", " "))

    ctx_gaps = []
    for gap in (weather_gap, soil_gap):
        if gap:
            gap["farm"] = farm.name
            ctx_gaps.append(gap)
    if not crops:
        ctx_gaps.append({
            "source": "crops", "state": "missing",
            "detail": f"{farm.name} has no crop record, so the twin has no plot to draw.",
            "link": "/crops", "as_of": None, "farm": farm.name})
    for crop in crops:
        if crop.area in (None, ""):
            ctx_gaps.append({
                "source": "plot_area", "state": "missing",
                "detail": f"{crop.crop_name} has no area recorded, so its tile is a placeholder "
                          "average and not a real relative size.",
                "link": "/crops", "as_of": _jsonable(crop.updated_at), "farm": farm.name})

    recorded_area = sum(r["area"] for r in rows if r["area"])
    farm_area_ha, farm_area_note = to_hectares(farm.area, farm.area_unit)
    crop_area_ha = sum(r["area_hectares"] or 0.0 for r in rows)
    completeness = _farm_completeness(crops, farm, soil["latest"], weather)

    return {
        "farm": {
            "id": farm.pk, "name": farm.name, "location": farm.location,
            "village": farm.village, "district": farm.district, "state": farm.state,
            "latitude": _num(farm.latitude), "longitude": _num(farm.longitude),
            "has_coordinates": farm.latitude is not None and farm.longitude is not None,
            "area": _num(farm.area), "area_unit": farm.area_unit,
            "area_hectares": farm_area_ha, "area_note": farm_area_note,
            "soil_type": farm.soil_type, "soil_type_label": farm.get_soil_type_display(),
            "irrigation_method": farm.irrigation_method,
            "irrigation_method_label": farm.get_irrigation_method_display(),
            "notes": farm.notes,
            "created_at": _jsonable(farm.created_at),
        },
        "totals": {
            "plot_count": len(rows),
            "active_crops": sum(1 for c in crops if c.status == c.Status.ACTIVE),
            "planned_crops": sum(1 for c in crops if c.status == c.Status.PLANNED),
            "harvested_crops": sum(1 for c in crops if c.status == c.Status.HARVESTED),
            "recorded_plot_area": round(recorded_area, 3),
            "recorded_plot_area_unit": rows[0]["area_unit"] if rows else farm.area_unit,
            "units": sorted({r["area_unit"] for r in rows if r["area_unit"]}),
            "mixed_units": len({(r["area_unit"] or "").lower() for r in rows}) > 1,
            "overallocation": (farm_area_ha is not None and crop_area_ha > farm_area_ha * 1.02),
            "overallocation_note": _area_reconciliation(rows, farm, farm_area_ha, crop_area_ha),
            "soil_tests": len(soil["history"]),
        },
        "layout": {
            "canvas": {"width": CANVAS_WIDTH, "height": CANVAS_HEIGHT, "gap": TILE_GAP},
            "basis": "Rectangle area is proportional to the area you recorded for each crop, "
                     "using hectares as the common scale. Position is packing order, not geography.",
        },
        "plots": rows,
        "weather": weather,
        "soil": soil,
        "irrigation": _irrigation_block(farm),
        "tasks": {**task_meta, "farm_level": counts_for(None)},
        "finance": _finance_block(user, farm, None),
        "history": _history(farm),
        "data_gaps": ctx_gaps,
        "record_completeness": {
            **completeness,
            "note": ("The twin can only draw what is on record; each item above is a real gap in "
                     "this farm's rows." if completeness["missing"] else
                     "Every field the twin reads is filled in for this farm."),
        },
        "limitations": LIMITATIONS,
        "overlay_notes": {
            "size": "Tile area is the area you recorded for that crop, converted to hectares where "
                    "the unit has one legal definition.",
            "stage": "Growth stage is arithmetic on your own sowing and expected harvest dates - "
                     "not a crop-growth model.",
            "tasks": "Task counts are this account's own calendar rows for that crop.",
            "cost": "Only expenses recorded against that crop row show on a tile; farm-wide costs "
                    "are deliberately not split across plots.",
            "health": "Crop-health counts are matched by the crop name you typed, not by a plot id, "
                      "so they are only as accurate as that name.",
            "risk": "A tile turns alert-coloured only for a state one of your rows actually "
                    "recorded.",
        },
        "generated_at": _jsonable(timezone.now()),
        "rule_version": planner.RULE_VERSION,
    }


def _history(farm):
    from crops.models import Crop
    from planning.models import HarvestEntry, SeasonPlan

    years_ago = timezone.now() - timedelta(days=365 * HISTORY_YEARS)
    closed = list(Crop.objects.filter(farm=farm).exclude(
        status__in=[Crop.Status.ACTIVE, Crop.Status.PLANNED]).order_by("-harvested_date")[:30])
    seasons = list(SeasonPlan.objects.filter(farm=farm, created_at__gte=years_ago)
                   .order_by("-sown_date", "-created_at")[:10])
    season_ids = [row.pk for row in seasons]
    entries = (list(HarvestEntry.objects.filter(plan_id__in=season_ids)
                   .select_related("plan").order_by("-recorded_on")[:60])
               if season_ids else [])
    recorded = {
        row["plan_id"]: _num(row["total"])
        for row in HarvestEntry.objects.filter(plan_id__in=season_ids).values("plan_id").annotate(
            total=Sum("quantity_quintal"))
    } if season_ids else {}
    return {
        "cultivation": [
            {
                "crop_id": crop.pk, "crop_name": crop.crop_name, "variety": crop.variety,
                "season": crop.season, "season_label": crop.get_season_display(),
                "status": crop.status, "status_label": crop.get_status_display(),
                "planted_date": _jsonable(crop.planted_date),
                "harvested_date": _jsonable(crop.harvested_date),
                "area": _num(crop.area), "area_unit": crop.area_unit or farm.area_unit,
                "notes": crop.notes,
            }
            for crop in closed
        ],
        "season_plans": [
            {
                "id": row.pk, "crop_name": row.crop_name, "season": row.season,
                "sown_date": _jsonable(row.sown_date),
                "expected_harvest_date": _jsonable(row.expected_harvest_date),
                "status": row.status, "area_hectares": _num(row.area_hectares),
                "projected_total_q": _num(row.projected_total_q),
                "recorded_harvest_q": recorded.get(row.pk),
            }
            for row in seasons
        ],
        "harvest_entries": [
            {
                "id": row.pk, "plan_id": row.plan_id, "crop_name": row.plan.crop_name,
                "recorded_on": _jsonable(row.recorded_on),
                "quantity_quintal": _num(row.quantity_quintal),
                "sold_price_per_quintal": _num(row.sold_price_per_quintal),
                "moisture_percent": _num(row.moisture_percent),
                "buyer_name": row.buyer_name,
            }
            for row in entries
        ],
        "window_years": HISTORY_YEARS,
        "note": ("Harvest history is the crop rows this farm has closed plus the harvest entries "
                 "saved on season plans. Anything unharvested is cultivation, not a yield."),
    }


# ------------------------------------------------------------------------- public services


def farm_index(user):
    """Every farm this account owns with the handful of numbers the farm switcher needs."""
    from crops.models import Crop

    out = []
    for farm in _farm_list(user):
        counts = dict(Crop.objects.filter(farm=farm).values_list("status").annotate(n=Count("id")))
        out.append({
            "id": farm.pk, "name": farm.name, "location": farm.location,
            "area": _num(farm.area), "area_unit": farm.area_unit,
            "soil_type_label": farm.get_soil_type_display(),
            "irrigation_method_label": farm.get_irrigation_method_display(),
            "plots": sum(counts.values()),
            "active": counts.get(Crop.Status.ACTIVE, 0),
            "planned": counts.get(Crop.Status.PLANNED, 0),
            "harvested": counts.get(Crop.Status.HARVESTED, 0),
            "created_at": _jsonable(farm.created_at),
        })
    return {"farms": out, "count": len(out), "basis": _BASIS}


def _farm_list(user):
    from farms.models import Farm

    return list(Farm.objects.filter(owner=user).order_by("name"))


def farm_twin(user, farm=None):
    """The whole twin for one farm, or a notice plus the first farm when none was chosen."""
    today = timezone.localdate()
    notice = ""
    if farm is None:
        farms = _farm_list(user)
        if not farms:
            return {"farm": None, "notice": "This account owns no farm yet, so there is nothing to "
                                            "draw. Add one under Farms.", "plots": [],
                    "limitations": LIMITATIONS, "basis": _BASIS}
        farm = farms[0]
        notice = (f"Showing {farm.name}. Pass ?farm=<id> to draw another of your "
                  f"{len(farms)} farm{'s' if len(farms) != 1 else ''}.")
    payload = _farm_payload(user, farm, today)
    payload["notice"] = notice
    payload["basis"] = _BASIS
    return payload


_BASIS = ("Every shape, number and flag on this page is read from your own saved records at the "
          "moment of the request. Nothing is stored, simulated or predicted by the twin itself.")


def plot_detail(user, farm, crop):
    """One tile opened: its records, its costs, its health rows and its planner actions."""
    from action_planner import services as planner

    today = timezone.localdate()
    counts_for, _ = _task_block(user, farm)
    soil, _ = _soil_block(farm, today)
    weather, _ = _weather_block(farm, today)

    row = _plot_row(crop, farm, today, counts_for)
    layout_tiles([row])
    row["flag_label"] = FLAG_LABELS.get(row["flag"], row["flag"].replace("_", " "))
    row["stage_label"] = (row["stage"] or {}).get("label") or row["flag_label"]
    row["health"] = _health_block(user, farm, crop.crop_name)
    row["finance"] = _finance_block(user, farm, crop)
    row["traceability"] = _trace_block(farm, crop.crop_name)
    row["tasks_detail"] = _crop_tasks(user, farm, crop, today)
    row["completeness"] = _completeness(crop, farm, soil["latest"], weather)
    row["tile_note"] = ("Sized from the area you recorded"
                        if not row["area_is_placeholder"]
                        else "Placeholder size - no area recorded for this crop")
    plan = planner.plan(user, farm=farm, crop=crop)
    return {
        "success": True,
        "plot": row,
        "farm": {"id": farm.pk, "name": farm.name, "area": _num(farm.area),
                 "area_unit": farm.area_unit,
                 "soil": soil["latest"], "weather": weather},
        "actions": plan["actions"],
        "action_counts": plan["counts"],
        "data_gaps": plan["data_gaps"],
        "rule_version": plan["rule_version"],
        "limitations": LIMITATIONS,
        "basis": _BASIS,
        "generated_at": _jsonable(timezone.now()),
    }


def _crop_tasks(user, farm, crop, today):
    from calendar_tasks.models import FarmTask

    rows = list(FarmTask.objects.filter(farmer=user, farm=farm, crop=crop)
                .order_by("due_date").annotate(planner_links=Count("source_action"))[:20])
    return [
        {"id": task.pk, "title": task.title, "due_date": _jsonable(task.due_date),
         "status": task.status, "status_label": task.get_status_display(),
         "priority": task.priority, "task_type": task.task_type,
         "from_planner": task.planner_links > 0,
         "overdue": task.due_date < today,
         "description": task.description}
        for task in rows
    ]
