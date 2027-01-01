"""AI Farm Action Planner - turn this farmer's own rows into prioritised, explainable actions.

Two rules govern everything here, and they are the two rules the product brief insists on.

1. **Nothing is invented.** An action exists only because a row in this database says so, and
   `supporting_data` carries the exact values that triggered it. A cost band is the min and max
   of what *this farmer* recorded in the ledger for that category; with no such rows the band is
   `None` and `cost_unavailable_reason` says which records are missing. Weather is read from the
   cached `WeatherRecord` / generated `WeatherAlert` rows, so "no fresh cache" is reported as a
   gap instead of a guessed forecast. Confidence is a documented band with a stated reason -
   never a probability nobody computed.

2. **A plan is only useful if it survives a decision.** `generate()` is idempotent per
   (`rule_key`, `farm`, `crop`): an action the farmer is still working through is refreshed in
   place rather than duplicated, a dismissed action is suppressed (and counted, so the UI can
   say so), and accepting an action creates a real `calendar_tasks.FarmTask` inside a
   transaction. When that task is completed and the farmer records the result, the next
   generation reads that outcome (`_outcome_context`) and says what it says - "you tried this on
   <date> and recorded no change" - which is a documented rule behaviour, not a learning model.
   Nothing here retrains or alters the crop classifier or any other artifact.

Optional sibling apps (`traceability`) are resolved lazily inside the rules and degrade to a
reported gap, never a crash.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Q
from django.db.utils import OperationalError, ProgrammingError
from django.utils import timezone

logger = logging.getLogger(__name__)

#: Bumped whenever the rule set's meaning changes, so a card can show which rulebook produced it.
RULE_VERSION = "2026.10-r1"

# --- documented windows (the single source of truth for "stale") -----------------
SOIL_FRESH_DAYS = 365          # a soil test this old is still treated as current
SOIL_EXPIRED_DAYS = 730        # beyond this it is expired, not merely old
WEATHER_FRESH_HOURS = 24       # a cached forecast older than this is not actionable
HARVEST_LOOKAHEAD_DAYS = 14    # "harvest window open" means within this many days
LEDGER_QUIET_DAYS = 45         # no ledger row for this long, with an active crop, is a gap
FINANCE_WINDOW_DAYS = 730      # how far back a cost band may look at the farmer's own expenses
OUTCOME_RECENT_DAYS = 365      # how far back a recorded outcome is quoted
EXPIRE_AFTER_DAYS = 30         # a suggested date this far past is retired on the next generate
DISMISSED_TTL_DAYS = 180       # a dismissal is honoured for this long, then re-offered
IRRIGATION_DUE_GRACE_DAYS = 0

#: Statuses that mean "the farmer still owns this one" - generation refreshes instead of duplicating.
OPEN_STATUSES = (
    "pending", "scheduled", "accepted",
)

TASK_TYPES = {
    "soil": "other",
    "fertilizer": "fertilizing",
    "irrigation": "irrigation",
    "harvest": "harvesting",
    "sowing": "sowing",
    "pest": "pest_monitoring",
    "record": "other",
    "market": "other",
    "expert": "other",
    "other": "other",
}


class PlannerError(Exception):
    """Raised inside a service call to signal a refusal the view must answer as an error."""

    def __init__(self, code, message, status_code=400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


# ------------------------------------------------------------------ json primitives


def _jsonable(value):
    """Decimal/datetime -> something JSONField can store, without losing the number."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _data(value):
    return {key: _jsonable(val) for key, val in (value or {}).items()}


def _days_phrase(count):
    """Farmer-facing count - "today", "1 day", "5 days" - instead of "5 day(s)"."""
    if count == 0:
        return "today"
    return f"{abs(count)} day" + ("s" if abs(count) != 1 else "")


def _as_date(value):
    """Parse a `YYYY-MM-DD` string or date; anything else returns None."""
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _today(user=None):
    return timezone.localdate()


# ---------------------------------------------------------------------- scope helpers


def owned_farms(user):
    from farms.models import Farm

    return Farm.objects.filter(owner=user).order_by("name")


def resolve_farm(user, farm_id):
    """Return ``(farm, error)``: an owned Farm, ``None`` for "all my farms", or an error tuple.

    A farm the caller does not own answers ``not_found`` so the planner never reveals that
    somebody else has a farm with that id.
    """
    if not farm_id:
        return None, None
    from farms.models import Farm

    text = str(farm_id).strip()
    if not text.isdigit():
        return None, ("not_found", "No farm with that id belongs to you.")
    farm = Farm.objects.filter(pk=text, owner=user).first()
    if farm is None:
        return None, ("not_found", "No farm with that id belongs to you.")
    return farm, None


def resolve_crop(user, crop_id, farm=None):
    """Return ``(crop, error)`` for one of the caller's crops, optionally pinned to a farm."""
    if not crop_id:
        return None, None
    from crops.models import Crop

    text = str(crop_id).strip()
    if not text.isdigit():
        return None, ("not_found", "No crop with that id belongs to you.")
    qs = Crop.objects.filter(pk=text, farm__owner=user)
    if farm is not None:
        qs = qs.filter(farm=farm)
    crop = qs.select_related("farm").first()
    if crop is None:
        return None, ("not_found", "No crop with that id belongs to you.")
    return crop, None


# ------------------------------------------------------------------- crop stage, derived


def crop_stage(crop, today):
    """Where an active crop sits between planting and its own expected harvest date.

    Pure arithmetic over the two dates the farmer typed, and it says so in `basis`. There is no
    phenology model here and no growth model is claimed: when either date is missing the stage is
    ``None`` and the caller is told which date is absent.
    """
    if crop is None:
        return None
    planted, expected = crop.planted_date, crop.expected_harvest_date
    if planted is None and expected is None:
        return None
    if planted is None:
        return {
            "stage": None,
            "label": "Sowing date not recorded",
            "days_since_planting": None,
            "days_to_expected_harvest": (expected - today).days,
            "basis": "Derived from your expected harvest date only; no planting date on file.",
            "missing": ["planted_date"],
        }
    if expected is None:
        return {
            "stage": None,
            "label": "Harvest date not recorded",
            "days_since_planting": (today - planted).days,
            "days_to_expected_harvest": None,
            "basis": "Derived from your planting date only; no expected harvest date on file.",
            "missing": ["expected_harvest_date"],
        }
    total = (expected - planted).days
    elapsed = (today - planted).days
    if total <= 0:
        return {
            "stage": "unknown",
            "label": "Dates inconsistent",
            "days_since_planting": elapsed,
            "days_to_expected_harvest": (expected - today).days,
            "basis": "The expected harvest date is not after the planting date, so no window can "
                     "be derived. Fix the dates on the crop record.",
            "missing": [],
        }
    progress = min(max(elapsed / total, 0.0), 1.0)
    if progress < 0.15:
        stage, label = "establishment", "Establishment / just sown"
    elif progress < 0.50:
        stage, label = "vegetative", "Vegetative growth"
    elif progress < 0.85:
        stage, label = "reproductive", "Reproductive / flowering"
    else:
        stage, label = "pre_harvest", "Late reproductive / pre-harvest"
    return {
        "stage": stage,
        "label": label,
        "days_since_planting": elapsed,
        "days_to_expected_harvest": (expected - today).days,
        "progress_fraction": round(progress, 3),
        "basis": "Arithmetic on the planting and expected harvest dates you recorded - this is a "
                 "calendar window, not a crop-growth model.",
        "missing": [],
    }


# ------------------------------------------------------------------------- data gaps


def _gap(source, state, detail, action_link="", record_date=None):
    return {"source": source, "state": state, "detail": detail, "link": action_link,
            "as_of": _jsonable(record_date)}


def soil_snapshot(farm, today):
    """Latest soil test for a farm, with its age and the documented ratings.

    Returns ``(payload, gap)``. `payload` is None when the farm has no test at all; the gap
    always states the truth in words the UI can show unedited.
    """
    from soil.models import SoilTest
    from soil.services import rating_for

    test = SoilTest.objects.filter(farm=farm).order_by("-test_date", "-created_at").first()
    if test is None:
        return None, _gap("soil", "missing",
                          f"{farm.name} has no soil test on record, so no nutrient-based action "
                          "can be justified.", "/soil")
    age = (today - test.test_date).days
    state = "ok" if age <= SOIL_FRESH_DAYS else ("stale" if age <= SOIL_EXPIRED_DAYS else "expired")
    detail = (f"Latest test dated {test.test_date.isoformat()} ({age} days old). "
              f"Guidance window: {SOIL_FRESH_DAYS} days.")
    payload = {
        "test_id": test.pk,
        "test_date": test.test_date,
        "age_days": age,
        "state": state,
        "ratings": rating_for(test),
        "lab_name": test.lab_name,
        "values": {
            field: getattr(test, field)
            for field in ("ph", "nitrogen", "phosphorus", "potassium", "organic_carbon",
                          "sulfur", "zinc", "iron", "ec")
            if getattr(test, field, None) is not None
        },
    }
    if state != "ok":
        return payload, _gap("soil", state, detail, "/soil", test.test_date)
    return payload, None


def weather_snapshot(farm, today):
    """Cached forecast + generated alert rows the planner is allowed to speak from."""
    from weather.models import WeatherAlert, WeatherRecord

    record = WeatherRecord.objects.filter(farm=farm).order_by("-fetched_at").first()
    alerts = list(WeatherAlert.objects.filter(farmer=farm.owner, farm=farm, is_read=False)
                  .order_by("-created_at")[:10])
    age_hours = None
    if record is not None and record.fetched_at is not None:
        age_hours = int((timezone.now() - timezone.localtime(record.fetched_at)).total_seconds() // 3600)
    fresh = record is not None and age_hours is not None and age_hours <= WEATHER_FRESH_HOURS
    gap = None
    if record is None:
        gap = _gap("weather", "missing",
                   f"No forecast has ever been cached for {farm.name}. Open the weather page to "
                   "pull one; until then the planner will not mention rain, heat or frost.",
                   "/weather")
    elif not fresh:
        gap = _gap("weather", "stale",
                   f"The cached forecast for {farm.name} is {age_hours} hours old, so it is not "
                   "used for any action. Refresh the weather page.",
                   "/weather", record.fetched_at)
    return {
        "record_id": record.pk if record else None,
        "fetched_at": record.fetched_at if record else None,
        "age_hours": age_hours,
        "is_fresh": fresh,
        "current": (record.current or {}) if (record and fresh) else {},
        "daily": (record.daily or [])[:7] if (record and fresh) else [],
        "alerts": alerts,
    }, gap


def finance_snapshot(user, farm, crop, today):
    """This farmer's own ledger, aggregated per category - the only legal source of a cost band."""
    from farm_finance.models import Transaction

    since = today - timedelta(days=FINANCE_WINDOW_DAYS)
    # The whole ledger, not just this farm: cost_band falls back to it when this farm has no
    # entry in the category, and says in the band's own words that the scope is the wider ledger.
    rows = list(
        Transaction.objects.filter(
            farmer=user, type=Transaction.Type.EXPENSE, date__gte=since,
        ).order_by("-date")[:400]
    )
    farm_rows = [row for row in rows if farm is not None and row.farm_id == farm.pk]
    crop_rows = [row for row in farm_rows if crop is not None and row.crop_id == crop.pk]
    quiet_since = today - timedelta(days=LEDGER_QUIET_DAYS)
    recent_any = Transaction.objects.filter(farmer=user, date__gte=quiet_since).exists()
    income_since = today - timedelta(days=LEDGER_QUIET_DAYS)
    income = list(Transaction.objects.filter(
        farmer=user, type=Transaction.Type.INCOME, date__gte=income_since,
        farm=farm)[:20])
    return {
        "window_days": FINANCE_WINDOW_DAYS,
        "farm_expense_rows": len(farm_rows),
        "ledger_expense_rows": len(rows),
        "crop_expense_rows": len(crop_rows),
        "farm_amounts": farm_rows,
        "ledger_amounts": rows,
        "recent_activity": recent_any,
        "income_rows": income,
        "crop": crop,
    }


def cost_band(finance, category, today):
    """Min/max over the farmer's OWN recorded expenses in one ledger category.

    Returns ``(dict_or_None, reason)``. The band is never a rate card, a market price or a
    per-acre norm from outside this database; if the ledger has nothing, the reason explains
    exactly what is missing and the caller leaves the cost fields empty.
    """
    from farm_finance.models import Transaction

    rows = [row for row in finance["farm_amounts"] if row.category == category]
    scope = "on this farm"
    if not rows:
        rows = [row for row in finance["ledger_amounts"] if row.category == category]
        scope = "in your whole ledger (this farm has no entry there yet)"
    if not rows:
        return None, (f"No '{category}' expense is in your records - not on this farm and not "
                      f"anywhere else in your ledger over the last {FINANCE_WINDOW_DAYS} days - so "
                      "this app has no basis for a cost estimate. Record what you actually paid "
                      "under Finance and the plan will use it.")
    amounts = sorted(Decimal(str(row.amount)) for row in rows)
    newest = max(row.date for row in rows)
    if len(amounts) == 1:
        low = high = amounts[0]
        basis = f"One '{category}' expense you recorded {scope}, dated {newest.isoformat()}."
        confidence = "low"
        confidence_reason = "A single past bill is a weak basis - treat it as the order of magnitude only."
    else:
        low, high = amounts[0], amounts[-1]
        basis = (f"Min and max of the {len(amounts)} '{category}' expenses you recorded {scope} "
                 f"since {min(row.date for row in rows).isoformat()}.")
        confidence = "medium"
        confidence_reason = "Your own bill range, not a market rate; it ignores size of the job."
    return {
        "cost_min": low,
        "cost_max": high,
        "cost_basis": basis,
        "cost_confidence": confidence,
        "cost_confidence_reason": confidence_reason,
        "sample_count": len(amounts),
        "newest_date": newest,
    }, None


# ------------------------------------------------------------------ outcome awareness


def _prior_decision(user, farm, crop, rule_key, today):
    """The farmer's own recorded history for this rule on this farm/crop.

    Returns ``None`` or a dict describing the most recent completed, outcome-recorded action.
    This is how step 10 of the brief lands in reality: a recorded result changes the wording and
    the confidence of the next suggestion, and nothing else.
    """
    from action_planner.models import FarmAction

    qs = FarmAction.objects.filter(
        farmer=user, farm=farm, rule_key=rule_key,
        status=FarmAction.Status.ACCEPTED,
        outcome__isnull=False,
        outcome_recorded_at__gte=timezone.now() - timedelta(days=OUTCOME_RECENT_DAYS),
    ).order_by("-outcome_recorded_at")
    if crop is not None:
        qs = qs.filter(crop=crop)
    prior = qs.first()
    if prior is None:
        return None
    label = prior.get_outcome_display().lower()
    return {
        "action_id": prior.pk,
        "outcome": prior.outcome,
        "outcome_label": label,
        "recorded_on": prior.outcome_recorded_at.date().isoformat() if prior.outcome_recorded_at else None,
        "note": (prior.outcome_note or "").strip(),
        "task_completed": prior.task.completed_at.isoformat() if (prior.task and prior.task.completed_at) else None,
    }


#: How each recorded outcome reads inside a sentence, so the card never has to say
#: "the situation no_change".
OUTCOME_PHRASES = {
    "improved": "improved",
    "no_change": "did not visibly change",
    "worse": "got worse",
    "not_applicable": "turned out not to apply to this field",
}


def _outcome_sentence(prior, crop_label=""):
    """Plain-language version of the above, used verbatim on the card."""
    if prior is None:
        return ""
    on = f" on {prior['recorded_on']}" if prior["recorded_on"] else ""
    note = f' You wrote: "{prior["note"]}"' if prior["note"] else ""
    scope = f" for {crop_label}" if crop_label else ""
    phrase = OUTCOME_PHRASES.get(prior["outcome"], prior["outcome_label"])
    return (f"You accepted this same advice{scope} and recorded that the situation "
            f"{phrase}{on}.{note}")


# ---------------------------------------------------------------------------- the rules
#
# A rule is `f(ctx) -> dict | None`. Every dict it returns must satisfy ACTION_FIELDS below;
# `_build()` fills the defaults so no field can ever be silently absent.


ACTION_FIELDS = (
    "key", "title", "reason", "detail", "supporting_data", "source_tables", "priority",
    "task_type", "link",
)

_SOIL_NUTRIENT_RULES = {
    "nitrogen": {
        "key": "soil.nitrogen_low",
        "title": "Available nitrogen is low - plan a nitrogen top-dressing",
        "crop_hint": "nitrogen",
        "warning": "Split nitrogen into doses and water it in. Rates above what a lab "
                   "prescription supports burn roots and leach; verify before scaling up.",
    },
    "phosphorus": {
        "key": "soil.phosphorus_low",
        "title": "Available phosphorus is low - apply the basal dose before sowing",
        "crop_hint": "phosphorus",
        "warning": "Phosphorus is immobile in soil; broadcasting late does little. Place it near "
                    "the root zone at or before planting.",
    },
    "potassium": {
        "key": "soil.potassium_low",
        "title": "Available potassium is low - correct it during the season",
        "crop_hint": "potassium",
        "warning": "Potassium deficiency shows up late in the season; correcting it after "
                    "flowering mostly recovers quality, not yield.",
    },
    "organic_carbon": {
        "key": "soil.organic_carbon_low",
        "title": "Organic carbon is low - build it with compost or a green-manure crop",
        "crop_hint": "organic carbon",
        "warning": "Green-manure must be ploughed in before it sets seed, or it becomes a weed.",
    },
    "sulfur": {
        "key": "soil.sulfur_low",
        "title": "Available sulphur is low - use a sulphur-containing fertiliser",
        "crop_hint": "sulphur",
        "warning": "Oilseed and pulses respond strongly to sulphur; cereals less so. Check the "
                    "crop actually needs it before spending.",
    },
    "zinc": {
        "key": "soil.zinc_low",
        "title": "Available zinc is low - consider a zinc correction",
        "crop_hint": "zinc",
        "warning": "Zinc rates are small and toxicity is real; do not repeat a soil application "
                    "in the same season as a foliar spray without advice.",
    },
    "iron": {
        "key": "soil.iron_low",
        "title": "Available iron is low - check drainage and pH before dosing",
        "crop_hint": "iron",
        "warning": "Iron shortage is usually a pH or waterlogging symptom, not a supply problem; "
                    "correcting the cause beats repeating chelates.",
    },
}


def _soil_actions(ctx):
    """Every nutrient rule reads the same ratings object; nothing is extrapolated."""
    from soil.services import SOIL_RANGES

    soil = ctx["soil"]
    if soil is None:
        return [
            {
                "key": "soil.no_test",
                "title": "Get a soil test before spending on fertiliser",
                "reason": f"{ctx['farm'].name} has no soil test on record, so any nutrient advice "
                          "would be a guess.",
                "detail": "Record a lab test under Soil health (pH, N, P, K, organic carbon; add "
                          "S/Zn/Fe and EC if the lab offers them). Once it is saved the planner can "
                          "read it and stop guessing.",
                "supporting_data": {"soil_tests_on_file": 0, "farm": ctx["farm"].name},
                "source_tables": ["soil_soiltest"],
                "priority": "high",
                "task_type": TASK_TYPES["soil"],
                "link": "/soil",
                "cost_category": None,
                "warning": "Do not apply fertiliser on the assumption that a shortage exists - "
                           "unmeasured applications are the most common way to waste money here.",
                "confidence": "high",
                "confidence_reason": "Certain: the absence of the record is itself the fact.",
            }
        ]
    actions = []
    ratings = soil["ratings"]
    stale = soil["state"] != "ok"
    for field, spec in _SOIL_NUTRIENT_RULES.items():
        level = ratings.get(field)
        if level != "low":
            continue
        value = soil["values"].get(field)
        range_ = SOIL_RANGES[field]
        low_limit = range_["low_max"]
        unit = range_.get("unit", "")
        actions.append({
            "key": spec["key"],
            "title": spec["title"],
            "reason": f"Your soil test of {soil['test_date'].isoformat()} measured {spec['crop_hint']} "
                      f"at {value} {unit}, under the {low_limit} {unit} low limit this app rates "
                      "soil against.",
            "detail": "Correct it with the nutrient-specific source your supplier stocks, in the "
                      "window the crop can still use. AgriSathi has no rate table, so the amount "
                      "comes from your lab report or an agronomist.",
            "supporting_data": {
                "soil_test_id": soil["test_id"],
                "test_date": soil["test_date"],
                "field": field,
                "measured": value,
                "low_limit": low_limit,
                "unit": unit,
                "rating": level,
                "age_days": soil["age_days"],
                "lab_name": soil["lab_name"] or None,
            },
            "source_tables": ["soil_soiltest", "farm_finance_transaction"],
            "priority": "medium" if stale else "high",
            "task_type": TASK_TYPES["fertilizer"],
            "link": "/soil",
            "cost_category": "fertilizer",
            "crop_hint": True,
            "warning": spec["warning"],
            "confidence": "low" if stale else "medium",
            "confidence_reason": (
                f"The test is {soil['age_days']} days old, past the {SOIL_FRESH_DAYS}-day guidance "
                "window, so the measured level may no longer hold." if stale else
                "Based directly on one measured value from your own lab report; a single season's "
                "measurement, not a soil test series."
            ),
        })
    ph = ratings.get("ph")
    if ph == "low":
        actions.append({
            "key": "soil.ph_acidic",
            "title": "Soil pH is acidic - plan a lime correction before the next sowing",
            "reason": f"pH {soil['values'].get('ph')} measured on {soil['test_date'].isoformat()} is "
                      "below the 5.5 acidic limit this app rates soil against.",
            "detail": "Work agricultural lime (or dolomite where magnesium is also low) in ahead of "
                      "the next crop so it has time to react; a top-dressing mid-season does little.",
            "supporting_data": {"soil_test_id": soil["test_id"], "ph": soil["values"].get("ph"),
                                "test_date": soil["test_date"]},
            "source_tables": ["soil_soiltest"],
            "priority": "medium",
            "task_type": TASK_TYPES["soil"],
            "link": "/soil",
            "cost_category": "other",
            "warning": "Lime over-dosing locks up phosphorus and zinc. Get the rate from the lab "
                       "report rather than repeating a neighbour's tonnage.",
        })
    elif ph == "high":
        actions.append({
            "key": "soil.ph_alkaline",
            "title": "Soil pH is alkaline - add organic matter and consider gypsum",
            "reason": f"pH {soil['values'].get('ph')} measured on {soil['test_date'].isoformat()} is "
                      "above the 7.5 alkaline limit this app rates soil against.",
            "detail": "Composted farm waste plus gypsum over two or three seasons is the practical "
                      "route; expect a slow change, not a one-season fix.",
            "supporting_data": {"soil_test_id": soil["test_id"], "ph": soil["values"].get("ph"),
                                "test_date": soil["test_date"]},
            "source_tables": ["soil_soiltest"],
            "priority": "medium",
            "task_type": TASK_TYPES["soil"],
            "link": "/soil",
            "cost_category": "other",
            "warning": "Gypsum helps sodic soils specifically; on merely alkaline soils it is "
                       "mostly cost. Check the EC reading before buying it.",
        })
    if ratings.get("ec") == "high":
        actions.append({
            "key": "soil.ec_saline",
            "title": "Salinity is high - drain, leach and hold back on fertiliser",
            "reason": f"EC {soil['values'].get('ec')} dS/m on {soil['test_date'].isoformat()} is above "
                      "the 4 dS/m saline limit this app rates soil against.",
            "detail": "Improve drainage, apply irrigation in enough volume to leach salts past the "
                      "root zone, and reduce fertiliser doses until EC comes down.",
            "supporting_data": {"soil_test_id": soil["test_id"], "ec": soil["values"].get("ec"),
                                "test_date": soil["test_date"]},
            "source_tables": ["soil_soiltest", "irrigation_irrigationschedule"],
            "priority": "high",
            "task_type": TASK_TYPES["irrigation"],
            "link": "/soil",
            "cost_category": "irrigation",
            "warning": "Leaching needs clean drainage. Without an outlet it raises the water table "
                       "and makes the problem worse.",
        })
    if stale:
        actions.append({
            "key": "soil.retest",
            "title": "Re-test the soil - the current report is outside the guidance window",
            "reason": f"The latest test for {ctx['farm'].name} is dated "
                      f"{soil['test_date'].isoformat()}, {soil['age_days']} days old; the documented "
                      f"window is {SOIL_FRESH_DAYS} days.",
            "detail": "Save a fresh test under Soil health. Anything this planner says about "
                      "nutrients inherits the age of that report.",
            "supporting_data": {"soil_test_id": soil["test_id"], "test_date": soil["test_date"],
                                "age_days": soil["age_days"], "window_days": SOIL_FRESH_DAYS},
            "source_tables": ["soil_soiltest"],
            "priority": "high" if soil["state"] == "expired" else "low",
            "task_type": TASK_TYPES["soil"],
            "link": "/soil",
            "cost_category": None,
        })
    for action in actions:
        action.setdefault("confidence", "low" if stale else "medium")
        action.setdefault(
            "confidence_reason",
            f"Derived from a soil test {soil['age_days']} days old." if stale else
            "Derived from your own lab report; one measurement, not a series.")
        action["is_stale"] = stale
        if stale:
            action["staleness_note"] = (
                f"The soil test behind this is {soil['age_days']} days old, outside the "
                f"{SOIL_FRESH_DAYS}-day guidance window.")
        action["data_as_of"] = timezone.make_aware(
            datetime.combine(soil["test_date"], datetime.min.time())) if soil["test_date"] else None
    return actions


def _crop_record_actions(ctx):
    """Completeness of the crop record itself - the planner refuses to guess dates it does not have."""
    crop = ctx["crop"]
    actions = []
    if crop is None and not ctx["active_crops"]:
        actions.append({
            "key": "crop.none_active",
            "title": f"Record what is actually growing in {ctx['farm'].name}",
            "reason": "This farm has no crop in the planned or active state, so crop-stage advice "
                      "cannot be produced for it.",
            "detail": "Add the current crop under Crops with its season, sowing date and expected "
                      "harvest date. The planner reads both dates to place every other action.",
            "supporting_data": {"active_crops": 0, "farm": ctx["farm"].name},
            "source_tables": ["crops_crop"],
            "priority": "high",
            "task_type": TASK_TYPES["sowing"],
            "link": "/crops",
            "cost_category": None,
            "confidence": "high",
            "confidence_reason": "Certain: it is a count over your own crop rows.",
        })
    if crop is not None:
        missing = [label for label, value in (
            ("sowing date", crop.planted_date),
            ("expected harvest date", crop.expected_harvest_date),
        ) if value is None]
        if missing:
            actions.append({
                "key": "crop.dates_missing",
                "title": f"Complete the {crop.crop_name} record - " + " and ".join(missing) + " is blank",
                "reason": f"{', '.join(missing).capitalize()} is not saved for this crop, so growth "
                          "stage, harvest window and cost timing all fall back to 'unknown'.",
                "detail": "Fill the dates in under Crops. Everything downstream - harvest planning, "
                          "marketplace listing, insurance loss windows - reads them.",
                "supporting_data": {"crop": crop.crop_name, "crop_id": crop.pk,
                                    "planted_date": crop.planted_date,
                                    "expected_harvest_date": crop.expected_harvest_date,
                                    "status": crop.status},
                "source_tables": ["crops_crop"],
                "priority": "medium",
                "task_type": TASK_TYPES["record"],
                "link": "/crops",
                "cost_category": None,
                "confidence": "high",
                "confidence_reason": "Certain: read straight off your crop row.",
            })
    return actions


def _harvest_actions(ctx):
    crop = ctx["crop"] or (ctx["active_crops"][0] if ctx["active_crops"] else None)
    if crop is None:
        return []
    expected = crop.expected_harvest_date
    today = ctx["today"]
    if expected is None:
        return []
    days_left = (expected - today).days
    if days_left > HARVEST_LOOKAHEAD_DAYS:
        return []
    stage = ctx["crop_stage"] or {}
    if days_left == 0:
        when = "is today"
    elif days_left > 0:
        when = f"is {_days_phrase(days_left)} from today"
    else:
        when = f"passed {_days_phrase(days_left)} ago"
    return [{
        "key": "harvest.window_open",
        "title": f"Harvest window for {crop.crop_name} is open - arrange labour and storage",
        "reason": f"You recorded {expected.isoformat()} as the expected harvest date, which {when} "
                  f"- inside the {HARVEST_LOOKAHEAD_DAYS}-day window the planner treats as ready.",
        "detail": "Confirm pickers and equipment hire now, check the storage or drying route, and "
                  "decide whether the lot goes to market or into a traceability batch. If the real "
                  "date moves, correct it on the crop record.",
        "supporting_data": {"crop_id": crop.pk, "crop": crop.crop_name,
                            "expected_harvest_date": expected, "days_from_today": days_left,
                            "derived_stage": stage.get("label"), "area": crop.area,
                            "area_unit": crop.area_unit or crop.farm.area_unit},
        "source_tables": ["crops_crop", "farm_finance_transaction", "marketplace_producelisting"],
        "priority": "high",
        "task_type": TASK_TYPES["harvest"],
        "link": "/crops",
        "crop": crop,
        "cost_category": "labor",
        "confidence": "medium" if days_left >= 0 else "low",
        "confidence_reason": "Driven by the harvest date you typed" + (
            ", which has already passed - so the crop is either late or the record needs updating."
            if days_left < 0 else " - weather and the crop's own pace can still move it.")
        ,
        "data_as_of": timezone.make_aware(datetime.combine(expected, datetime.min.time())),
        "warning": "The date is your own estimate, not a forecast. Harvesting to the calendar "
                   "instead of the grain can cost more than waiting.",
    }]


def _weather_actions(ctx):
    """Speak only from cached rows. No live call, no invented forecast."""
    weather = ctx["weather"]
    actions = []
    today = ctx["today"]
    crop = ctx["crop"] or (ctx["active_crops"][0] if ctx["active_crops"] else None)
    crop_label = crop.crop_name if crop else None
    as_of = timezone.localtime(weather["fetched_at"]) if weather["fetched_at"] else None

    if not weather["is_fresh"]:
        # The gap panel promises that a stale cache "is not used for any action". The alert rows
        # are derived from that same cache, so honour the promise instead of half-keeping it.
        return actions

    heavy = [a for a in weather["alerts"] if a.alert_type == "heavy_rain"]
    heat = [a for a in weather["alerts"] if a.alert_type == "heat"]
    frost = [a for a in weather["alerts"] if a.alert_type == "frost"]
    wind = [a for a in weather["alerts"] if a.alert_type == "wind"]

    for group, key, title, detail, task in (
        (heavy, "weather.heavy_rain",
         "Heavy rain is on the cached forecast - hold off on field operations",
         "Postpone fertiliser, spraying and harvesting until the ground carries weight again; "
         "opening a drain check now is cheaper than re-doing a washed-out dose later.",
         TASK_TYPES["irrigation"]),
        (heat, "weather.heat_risk",
         "Heat stress risk on the cached forecast - shift irrigation to the cooler hours",
         "Water early morning or late evening so the crop gets it before midday demand, and hold "
         "any foliar application back until temperatures drop.",
         TASK_TYPES["irrigation"]),
        (frost, "weather.frost_risk",
         "Frost risk on the cached forecast - a light pre-dawn irrigation raises the canopy",
         "Light overhead irrigation before sunrise releases latent heat and buys a couple of "
         "degrees at the growing point. Only works where the site can drain it.",
         TASK_TYPES["irrigation"]),
        (wind, "weather.strong_wind",
         "Strong wind on the cached forecast - skip spraying and re-check stakes",
         "Spraying in wind puts most of the tank on the neighbour's field, and tall crops lodge. "
         "Delay to a calm window.",
         TASK_TYPES["other"]),
    ):
        if not group:
            continue
        alert = group[0]
        actions.append({
            "key": key,
            "title": title,
            "reason": (alert.message or "").strip() or "An alert row exists for this farm.",
            "detail": detail,
            "supporting_data": {
                "alert_id": alert.pk, "alert_type": alert.alert_type,
                "severity": alert.severity, "created_at": alert.created_at,
                "forecast_cached_at": weather["fetched_at"], "age_hours": weather["age_hours"],
                "source": alert.source,
            },
            "source_tables": ["weather_weatheralert", "weather_weatherrecord"],
            "priority": "high" if alert.severity == "high" else "medium",
            "task_type": task,
            "link": "/alerts",
            "cost_category": None,
            "confidence": "medium" if alert.severity == "high" else "low",
            "confidence_reason": "A model-generated alert stored on this farm, derived from a "
                                 "forecast cached " + (
                                     f"{weather['age_hours']} hours ago." if weather["age_hours"] is not None
                                     else "at an unknown time."),
            "data_as_of": alert.created_at,
            "warning": "Generated by the forecast model in this app - it is not an official "
                       "meteorological warning.",
        })
    if weather["daily"]:
        # The next dry spell inside the cached 7-day window is worth an irrigation decision.
        wet_days = [row for row in weather["daily"]
                    if isinstance(row, dict) and (row.get("precip_mm") or 0) >= 10]
        if not wet_days and crop is not None:
            first = weather["daily"][0]
            actions.append({
                "key": "weather.no_rain_expected",
                "title": "No meaningful rain in the cached 7-day window - irrigate on schedule",
                "reason": f"The forecast cached for {ctx['farm'].name} on "
                          f"{timezone.localtime(weather['fetched_at']).strftime('%Y-%m-%d %H:%M')} "
                          "has no day above 10 mm, so rain will not cover the crop's demand.",
                "detail": "Keep to the irrigation schedule rather than borrowing from it. Check the "
                          "soil moisture at depth before extending any interval.",
                "supporting_data": {
                    "fetched_at": weather["fetched_at"],
                    "days_in_window": len(weather["daily"]),
                    "max_precip_mm": max((row.get("precip_mm") or 0) for row in weather["daily"]
                                         if isinstance(row, dict)),
                    "first_day": {k: first.get(k) for k in ("date", "temp_max_c", "precip_mm")}
                                 if isinstance(first, dict) else {},
                    "crop": crop_label,
                },
                "source_tables": ["weather_weatherrecord", "irrigation_irrigationschedule"],
                "priority": "medium",
                "task_type": TASK_TYPES["irrigation"],
                "link": "/weather",
                "cost_category": "irrigation",
                "confidence": "medium",
                "confidence_reason": "A cached forecast, valid for a day, over the 7 days it covers.",
                "data_as_of": as_of,
            })
    return actions


def _irrigation_actions(ctx):
    from irrigation.models import IrrigationSchedule

    today = ctx["today"]
    due = IrrigationSchedule.objects.filter(
        farmer=ctx["user"], active=True, farm=ctx["farm"],
        next_due_date__lte=today + timedelta(days=1),
    )
    actions = []
    for schedule in due.select_related("crop", "farm")[:5]:
        overdue = (today - schedule.next_due_date).days
        crop_name = schedule.crop.crop_name if schedule.crop else None
        if overdue > 0:
            when = f"was due {_days_phrase(overdue)} ago ({schedule.next_due_date.isoformat()})"
            title_suffix = " now - it is overdue"
        elif overdue == 0:
            when = f"is due today ({schedule.next_due_date.isoformat()})"
            title_suffix = " today"
        else:
            when = f"is due {_days_phrase(overdue)} from today ({schedule.next_due_date.isoformat()})"
            title_suffix = f" - due in {_days_phrase(overdue)}"
        actions.append({
            "key": f"irrigation.due.{schedule.pk}",
            "title": f"Irrigate {crop_name or ctx['farm'].name}" + title_suffix,
            "reason": f"Your irrigation schedule (every {schedule.frequency_days} days, "
                      f"{schedule.get_method_display()}) {when}.",
            "detail": (schedule.amount_note or "").strip()
                      or "Run the scheduled irrigation. Adjust the frequency only if the crop "
                         "stage or the weather changed.",
            "supporting_data": {"schedule_id": schedule.pk, "method": schedule.method,
                                "frequency_days": schedule.frequency_days,
                                "next_due_date": schedule.next_due_date,
                                "days_overdue": overdue, "assumptions": schedule.assumptions,
                                "crop": crop_name},
            "source_tables": ["irrigation_irrigationschedule", "farm_finance_transaction"],
            "priority": "high" if overdue > 1 else "medium",
            "task_type": TASK_TYPES["irrigation"],
            "link": "/irrigation",
            "crop": schedule.crop,
            "cost_category": "irrigation",
            "confidence": "high" if overdue <= 3 else "medium",
            "confidence_reason": "Your own schedule row and its own due date; the schedule is "
                                 "assumption-based, not sensor-driven.",
            "data_as_of": timezone.make_aware(datetime.combine(schedule.next_due_date, datetime.min.time())),
            "warning": (schedule.assumptions or "").strip() or
                       "Schedule intervals are typed assumptions in this app - nothing measures "
                       "soil moisture.",
        })
    return actions


def _task_actions(ctx):
    from calendar_tasks.models import FarmTask

    today = ctx["today"]
    overdue = FarmTask.objects.filter(farmer=ctx["user"], farm=ctx["farm"]).exclude(
        status=FarmTask.Status.COMPLETED).filter(
        due_date__lt=today).exclude(source_action__isnull=False)[:5]
    actions = []
    for task in overdue.select_related("crop"):
        days = (today - task.due_date).days
        actions.append({
            "key": f"task.overdue.{task.pk}",
            "title": f"Overdue task: {task.title}",
            "reason": f"You set this task for {task.due_date.isoformat()}, "
                      f"{_days_phrase(days)} ago, and it is still "
                      f"{task.get_status_display().lower()}.",
            "detail": "Do it, re-date it, or cancel it on the tasks page. Leaving it overdue keeps "
                      "the dashboard and the planner showing stale work.",
            "supporting_data": {"task_id": task.pk, "due_date": task.due_date, "days_overdue": days,
                                "status": task.status, "task_type": task.task_type,
                                "crop_id": task.crop_id},
            "source_tables": ["calendar_tasks_farmtask"],
            "priority": "high" if days > 2 else task.priority,
            "task_type": task.task_type or TASK_TYPES["record"],
            "link": "/tasks",
            "crop": task.crop,
            "cost_category": None,
            "confidence": "high",
            "confidence_reason": "Read directly from your task row.",
            "data_as_of": timezone.make_aware(datetime.combine(task.due_date, datetime.min.time())),
        })
    return actions


def _finance_actions(ctx):
    """Money hygiene, from the farmer's own ledger. Never a market price or a norm."""
    finance = ctx["finance"]
    today = ctx["today"]
    crop = ctx["crop"] or (ctx["active_crops"][0] if ctx["active_crops"] else None)
    actions = []
    if crop is not None and not finance["recent_activity"]:
        actions.append({
            "key": "finance.ledger_quiet",
            "title": "Nothing recorded in the ledger for 45 days - capture what you spent",
            "reason": f"{crop.crop_name} is active, but this account has no transaction dated after "
                      f"{(today - timedelta(days=LEDGER_QUIET_DAYS)).isoformat()}.",
            "detail": "Log seed, fertiliser, labour, irrigation and transport as they happen. Profit "
                      "and cost reports, and every cost band on this page, are computed only from "
                      "what you record.",
            "supporting_data": {"quiet_window_days": LEDGER_QUIET_DAYS,
                                "crop": crop.crop_name, "active_crop_status": crop.status},
            "source_tables": ["farm_finance_transaction"],
            "priority": "medium",
            "task_type": TASK_TYPES["record"],
            "link": "/finance",
            "cost_category": None,
            "confidence": "high",
            "confidence_reason": "Certain: it is an existence check over your own rows.",
        })
    if crop is not None and crop.status == "harvested" and not finance["income_rows"]:
        actions.append({
            "key": "finance.income_not_recorded",
            "title": f"Record what {crop.crop_name} actually sold for",
            "reason": "This crop is marked harvested, but no income has been recorded against the "
                      f"farm in the last {LEDGER_QUIET_DAYS} days.",
            "detail": "Add the sale under Finance as a crop-sale income entry with the amount you "
                      "received. Orders completed on the marketplace do not write to the ledger by "
                      "design, so until you do this the profit figure is incomplete.",
            "supporting_data": {"crop_id": crop.pk, "crop": crop.crop_name,
                                "harvested_date": crop.harvested_date,
                                "income_rows_for_farm": len(finance["income_rows"])},
            "source_tables": ["farm_finance_transaction", "crops_crop"],
            "priority": "medium",
            "task_type": TASK_TYPES["record"],
            "link": "/finance",
            "crop": crop,
            "cost_category": None,
            "confidence": "high",
            "confidence_reason": "Both facts are your own rows: the harvest status and the ledger.",
            "data_as_of": timezone.make_aware(datetime.combine(
                crop.harvested_date or today, datetime.min.time())),
        })
    return actions


def _marketplace_actions(ctx):
    from marketplace.models import ProduceListing

    crop = ctx["crop"] or (ctx["active_crops"][0] if ctx["active_crops"] else None)
    if crop is None:
        return []
    expected = crop.expected_harvest_date
    today = ctx["today"]
    if expected is None or (expected - today).days > HARVEST_LOOKAHEAD_DAYS:
        return []
    open_listings = ProduceListing.objects.filter(
        seller=ctx["user"], farm=ctx["farm"]).exclude(
        status__in=[ProduceListing.Status.SOLD_OUT, ProduceListing.Status.REMOVED]).count()
    if open_listings:
        return []
    return [{
        "key": "market.prepare_listing",
        "title": f"Publish a produce listing for {crop.crop_name}",
        "reason": f"The harvest date you recorded is {expected.isoformat()}, inside the "
                  f"{HARVEST_LOOKAHEAD_DAYS}-day window, and this farm has no open listing.",
        "detail": "List it on the marketplace with the quantity you expect and where buyers pick "
                  "up. Listings are how buyers find you; nothing here sells it for you.",
        "supporting_data": {"crop": crop.crop_name, "expected_harvest_date": expected,
                            "open_listings_on_farm": 0},
        "source_tables": ["marketplace_producelisting", "crops_crop", "market_prices_marketprice"],
        "priority": "medium",
        "task_type": TASK_TYPES["market"],
        "link": "/my-listings",
        "crop": crop,
        "cost_category": None,
        "confidence": "medium",
        "confidence_reason": "Your own harvest estimate plus your own listing rows. This app has no "
                             "live mandi feed unless MARKET_DATA_API_KEY is configured, so it will "
                             "not tell you what to ask.",
        "data_as_of": timezone.make_aware(datetime.combine(expected, datetime.min.time())),
        "warning": "Price it yourself. Sample mandi rows in this app are flagged as seed data and "
                   "are not a live market price.",
    }]


def _health_actions(ctx):
    """Crop-health cases: escalate honestly when the image analysis could not run."""
    from disease_detection.models import Prediction

    today = ctx["today"]
    recent = list(Prediction.objects.filter(
        farmer=ctx["user"], created_at__gte=timezone.now() - timedelta(days=30)
    ).order_by("-created_at")[:20])
    if not recent:
        return []
    blocked = [row for row in recent if row.status != Prediction.Status.OK]
    actions = []
    if blocked:
        actions.append({
            "key": "health.expert_review",
            "title": "Photo analysis could not run - send the case to an expert instead",
            "reason": f"{len(blocked)} of your last {len(recent)} image analyses in 30 days produced "
                      "no diagnosis (the classifier is not installed on this deployment, or the "
                      "photo was unusable).",
            "detail": "Open a consultation with the photos and what you see in the field. An expert "
                      "can answer what a missing classifier cannot.",
            "supporting_data": {
                "attempts_30d": len(recent),
                "without_a_diagnosis": len(blocked),
                "statuses": sorted({row.status for row in blocked}),
                "latest_id": blocked[0].pk,
            },
            "source_tables": ["disease_detection_prediction", "consultations_consultationrequest"],
            "priority": "high",
            "task_type": TASK_TYPES["pest"],
            "link": "/consultations",
            "cost_category": None,
            "confidence": "high",
            "confidence_reason": "Counted from your own analysis history; the absence of a "
                                 "diagnosis is recorded per attempt.",
            "data_as_of": blocked[0].created_at,
            "warning": "This app never guesses a disease. Treat a 'no diagnosis' row as an unknown, "
                       "not as a healthy crop.",
        })
    uncertain = [row for row in recent
                 if row.status == Prediction.Status.OK and row.confidence is not None
                 and Decimal(str(row.confidence)) < Decimal("0.55")]
    if uncertain:
        actions.append({
            "key": "health.uncertain_diagnosis",
            "title": "Low-confidence diagnosis - get a second opinion before treating",
            "reason": f"The newest analysed photo returned '{uncertain[0].disease_name}' at "
                      f"{round(float(uncertain[0].confidence) * 100)}% probability, below the 55% "
                      "threshold this app treats as uncertain.",
            "detail": "Book an expert consultation with the same photo, or ask a field officer to "
                      "visit, before buying a treatment.",
            "supporting_data": {"prediction_id": uncertain[0].pk,
                                "disease_name": uncertain[0].disease_name,
                                "confidence": uncertain[0].confidence,
                                "model_file": (uncertain[0].raw_result or {}).get("model_file"),
                                "analysed_at": uncertain[0].created_at},
            "source_tables": ["disease_detection_prediction"],
            "priority": "high",
            "task_type": TASK_TYPES["pest"],
            "link": "/consultations",
            "cost_category": None,
            "confidence": "low",
            "confidence_reason": "The number is the classifier's own softmax value, and it is low - "
                                 "that is the whole reason for escalating.",
            "data_as_of": uncertain[0].created_at,
            "warning": "A probability from an image classifier is not a field diagnosis.",
        })
    return actions


def _traceability_actions(ctx):
    """Optional sibling app: degrade to nothing if it is not installed, never crash."""
    from django.apps import apps

    if not apps.is_installed("traceability"):
        return []
    try:
        from crops.models import Crop
        from traceability.models import ProduceBatch
    except (LookupError, OperationalError, ProgrammingError):
        return []
    today = ctx["today"]
    harvested = Crop.objects.filter(
        farm=ctx["farm"], status=Crop.Status.HARVESTED,
        harvested_date__gte=today - timedelta(days=60),
    )
    crop = ctx["crop"] if (ctx["crop"] and ctx["crop"].status == Crop.Status.HARVESTED) else None
    targets = [crop] if crop else list(harvested[:5])
    actions = []
    for row in targets:
        has_batch = ProduceBatch.objects.filter(farmer=ctx["user"], farm=ctx["farm"],
                                                crop_name=row.crop_name).exists()
        if has_batch:
            continue
        actions.append({
            "key": f"trace.batch.{row.pk}",
            "title": f"Create a traceability lot for the {row.crop_name} harvest",
            "reason": f"You marked this crop harvested on "
                      f"{(row.harvested_date or row.updated_at.date()).isoformat()} and this farm "
                      "has no produce batch for that crop.",
            "detail": "Open Traceability and record the lot: quantity, grade and the cultivation "
                      "events worth showing a buyer. The QR page states that AgriSathi has verified "
                      "nothing.",
            "supporting_data": {"crop_id": row.pk, "crop": row.crop_name,
                                "harvested_date": row.harvested_date, "batches_for_crop": 0},
            "source_tables": ["crops_crop", "traceability_producebatch"],
            "priority": "low",
            "task_type": TASK_TYPES["record"],
            "link": "/trace",
            "crop": row,
            "cost_category": None,
            "confidence": "medium",
            "confidence_reason": "Both rows are yours, but a missing lot is not a problem for the "
                                 "crop - only for what you can show a buyer.",
        })
    return actions


def _outcome_followup_actions(ctx):
    """When a farmer records that an accepted action changed nothing, the plan says so."""
    from action_planner.models import FarmAction

    qs = FarmAction.objects.filter(
        farmer=ctx["user"], farm=ctx["farm"],
        outcome__in=[FarmAction.Outcome.NO_CHANGE, FarmAction.Outcome.WORSE],
        task__isnull=False, task__completed_at__isnull=False,
        outcome_recorded_at__gte=timezone.now() - timedelta(days=OUTCOME_RECENT_DAYS),
    ).order_by("-outcome_recorded_at")[:3]
    actions = []
    for past in qs:
        actions.append({
            "key": f"outcome.review.{past.pk}",
            "title": f"Review what did not work: {past.title}",
            "reason": f"You accepted this action and recorded that the situation "
                      f"{past.get_outcome_display().lower()}"
                      + (f" - you wrote: \"{past.outcome_note}\"" if past.outcome_note else "")
                      + ".",
            "detail": "The rule that produced it reads the same records, so re-running it will "
                      "suggest the same thing. Take it to an expert consultation or a field visit "
                      "and record what was actually done.",
            "supporting_data": {"prior_action_id": past.pk, "rule_key": past.rule_key,
                                "outcome": past.outcome,
                                "recorded_on": past.outcome_recorded_at.date().isoformat()
                                if past.outcome_recorded_at else None,
                                "task_completed": past.task.completed_at.date().isoformat()},
            "source_tables": ["action_planner_farmaction", "calendar_tasks_farmtask"],
            "priority": "medium",
            "task_type": TASK_TYPES["record"],
            "link": "/planner",
            "crop": past.crop,
            "cost_category": None,
            "confidence": "high",
            "confidence_reason": "The farmer's own recorded outcome is the only input - it is not "
                                 "an inference.",
            "data_as_of": past.outcome_recorded_at,
        })
    return actions


#: The rulebook. Order is presentation order only; priority does the sorting.
RULES = (
    _soil_actions,
    _crop_record_actions,
    _harvest_actions,
    _weather_actions,
    _irrigation_actions,
    _task_actions,
    _finance_actions,
    _marketplace_actions,
    _health_actions,
    _traceability_actions,
    _outcome_followup_actions,
)

#: Rules whose advice is crop-specific, so the card can name the crop it was about.
CROP_SPECIFIC_PREFIXES = ("soil.", "harvest.", "market.", "crop.", "irrigation.", "weather.")


# --------------------------------------------------------------------- context assembly


def build_context(user, farm, crop=None, today=None):
    """Read every source once and return the dict the rules see, plus the data gaps."""
    from crops.models import Crop

    today = today or _today(user)
    gaps = []
    active_crops = list(Crop.objects.filter(
        farm=farm, status__in=[Crop.Status.ACTIVE, Crop.Status.PLANNED]
    ).order_by("-created_at")[:20])
    soil, soil_gap = soil_snapshot(farm, today)
    weather, weather_gap = weather_snapshot(farm, today)
    finance = finance_snapshot(user, farm, crop, today)
    stage = crop_stage(crop, today)
    if stage and stage.get("missing"):
        gaps.append(_gap(
            "crop_stage", "missing",
            f"Growth stage for {crop.crop_name} cannot be derived: "
            + ", ".join(stage["missing"]) + " is not recorded.", "/crops"))
    if weather_gap:
        gaps.append(weather_gap)
    if soil_gap:
        gaps.append(soil_gap)
    if not active_crops and crop is None:
        gaps.append(_gap("crops", "missing",
                         f"{farm.name} has no planned or active crop row.", "/crops"))
    if not finance["farm_amounts"]:
        gaps.append(_gap(
            "farm_finance", "missing",
            f"No expense has been recorded against {farm.name} in "
            f"{FINANCE_WINDOW_DAYS} days, so no cost estimate can be attached to any action.",
            "/finance"))
    # A plan across several farms must say WHICH farm a gap belongs to.
    for gap in gaps:
        gap["farm"] = farm.name
    return {
        "user": user,
        "farm": farm,
        "crop": crop,
        "today": today,
        "active_crops": active_crops,
        "crop_stage": stage,
        "soil": soil,
        "weather": weather,
        "finance": finance,
        "gaps": gaps,
    }


# --------------------------------------------------------------------- generation core


def _build_action(ctx, raw):
    """Fill every field the brief demands from a rule dict, so none can go missing."""
    from action_planner.models import FarmAction

    crop = ctx["crop"]
    crop_label = crop.crop_name if crop else None
    today = ctx["today"]
    key = raw["key"]
    rule_crop = raw.get("crop")
    if rule_crop is None and crop is not None and key.startswith(CROP_SPECIFIC_PREFIXES):
        rule_crop = crop
    data = {
        "farmer": ctx["user"],
        "farm": ctx["farm"],
        "crop": rule_crop,
        "rule_key": key,
        "rule_version": RULE_VERSION,
        "title": raw["title"][:200],
        "reason": raw.get("reason", ""),
        "detail": raw.get("detail", ""),
        "supporting_data": _data(raw.get("supporting_data")),
        "source_tables": list(raw.get("source_tables") or []),
        "link": raw.get("link", ""),
        "priority": raw.get("priority", "medium"),
        "task_type": raw.get("task_type") or TASK_TYPES["record"],
        "currency": "INR",
        "method": FarmAction.Method.RULES,
        "method_label": f"documented rule {key} (rulebook {RULE_VERSION})",
        "confidence": raw.get("confidence", "medium"),
        "confidence_reason": raw.get("confidence_reason", ""),
        "warning": raw.get("warning", ""),
        # When a rule has no source record to date itself against - an absence, not a row -
        # the honest stamp is the moment the plan was computed, not another table's timestamp.
        "data_as_of": raw.get("data_as_of") or timezone.now(),
        "is_stale": bool(raw.get("is_stale")),
        "staleness_note": raw.get("staleness_note", ""),
        "outcome_context": "",
        "generated_at": timezone.now(),
    }
    if not data["warning"]:
        data["warning"] = _default_warning(key)
    if not data["staleness_note"] and data["is_stale"]:
        data["staleness_note"] = "The underlying record is outside its documented freshness window."

    # timing: a suggested date plus a note explaining where it came from
    suggested = raw.get("suggested_date") or _default_date(key, ctx)
    data["suggested_date"] = suggested
    data["timing_note"] = raw.get("timing_note") or _timing_note(key, ctx, suggested)

    # cost: only ever from the farmer's own ledger
    category = raw.get("cost_category")
    if category:
        band, reason = cost_band(ctx["finance"], category, today)
        if band:
            data.update({
                "cost_min": band["cost_min"], "cost_max": band["cost_max"],
                "cost_basis": band["cost_basis"], "currency": "INR",
                "cost_unavailable_reason": "",
            })
            if data["confidence"] == "medium" and band["cost_confidence"] == "low":
                data["confidence_reason"] = (
                    f"{data['confidence_reason']} The cost band rests on {band['sample_count']} "
                    "ledger entry only.")
        else:
            data.update({"cost_min": None, "cost_max": None, "cost_basis": "",
                         "cost_unavailable_reason": reason})
    else:
        data.update({"cost_min": None, "cost_max": None, "cost_basis": "",
                     "cost_unavailable_reason":
                         "This action has no money component that this app can price from your "
                         "records, so no figure is shown."})

    # outcome memory
    prior = _prior_decision(ctx["user"], ctx["farm"], data["crop"], key, today)
    if prior:
        data["outcome_context"] = _outcome_sentence(prior, crop_label)
        if prior["outcome"] in (FarmAction.Outcome.NO_CHANGE, FarmAction.Outcome.WORSE):
            data["confidence"] = FarmAction.Confidence.LOW
            data["confidence_reason"] = (
                (data["confidence_reason"] + " ") if data["confidence_reason"] else ""
            ) + ("You already recorded that this did not help, so treat the suggestion as "
                 "unproven on your ground.")
        elif prior["outcome"] == FarmAction.Outcome.IMPROVED:
            data["confidence"] = FarmAction.Confidence.HIGH
            data["confidence_reason"] = (
                (data["confidence_reason"] + " ") if data["confidence_reason"] else ""
            ) + "You recorded that this same action improved the situation before."
    return data


def _default_warning(key):
    if key.startswith("soil."):
        return ("General practice derived from your own soil test, not a lab prescription. Rates "
                "and timing need your extension officer or an agronomist's sign-off.")
    if key.startswith(("irrigation.", "weather.")):
        return ("Based on records in this app, which are assumption- or forecast-driven. Nothing "
                "measures your soil or air here.")
    if key.startswith("harvest."):
        return "Timing comes from your own recorded dates; a calendar is not the crop."
    if key.startswith("health."):
        return "This is not a diagnosis. Escalate to an expert before treating."
    return ""


def _default_date(key, ctx):
    today = ctx["today"]
    if key.startswith("harvest.") or key.startswith("market."):
        crop = ctx["crop"] or (ctx["active_crops"][0] if ctx["active_crops"] else None)
        return crop.expected_harvest_date if crop else today
    if key.startswith("soil.retest") or key.startswith("soil.no_test"):
        return today + timedelta(days=14)
    if key.startswith("irrigation."):
        return today
    if key.startswith("task."):
        # the task is already past its own due date - proposing a later one is not advice
        return today
    if key.startswith("finance.") or key.startswith("crop."):
        return today + timedelta(days=7)
    if key.startswith("outcome.review"):
        return today + timedelta(days=7)
    return today + timedelta(days=3)


def _timing_note(key, ctx, suggested):
    today = ctx["today"]
    if key.startswith("irrigation."):
        return "Due now - the schedule row carries this date."
    if key.startswith("task."):
        return ("It has already missed its own due date - accepting puts it on today's list so the "
                "task page shows it as current work, not stale work.")
    if key.startswith("harvest."):
        crop = ctx["crop"] or (ctx["active_crops"][0] if ctx["active_crops"] else None)
        if crop and crop.expected_harvest_date:
            return f"Aligned to the harvest date you recorded ({crop.expected_harvest_date.isoformat()})."
    if key.startswith("weather."):
        return ("Within the cached forecast window; re-check after the next weather refresh "
                f"({WEATHER_FRESH_HOURS}h freshness rule).")
    if key.startswith("soil.") and "retest" not in key and "no_test" not in key:
        stage = ctx["crop_stage"] or {}
        if stage.get("label"):
            return (f"Stage read from your own dates: {stage['label']}. Nutrient corrections land "
                    "differently at each stage.")
    if suggested and suggested < today:
        return f"The date this was based on ({suggested.isoformat()}) has already passed."
    if suggested == today:
        return f"Due today ({suggested.isoformat()}) - your records put it in this week's work."
    if suggested:
        return f"Planned for {suggested.isoformat()} - {_days_phrase((suggested - today).days)} out."
    return "No timing could be derived from your records."


# ------------------------------------------------------------------------ the write path


def generate(user, farm=None, crop=None, today=None):
    """Build the plan for one farm (or every farm the account owns) and persist it.

    Idempotent per (rule_key, farm, crop): an open action is refreshed in place so its
    supporting data stays current and its decision survives; a dismissed action is suppressed
    for `DISMISSED_TTL_DAYS`; an accepted one is never duplicated.
    """
    from action_planner.models import FarmAction

    today = today or _today(user)
    farms = [farm] if farm else list(owned_farms(user))
    created, refreshed, suppressed_dismissed, suppressed_open = [], 0, [], []
    gaps = []
    expired = 0

    for target_farm in farms:
        ctx = build_context(user, target_farm,
                            crop if (crop and crop.farm_id == target_farm.pk) else None, today)
        gaps.extend(ctx["gaps"])
        # retire suggestions whose moment went by unattended
        expired += FarmAction.objects.filter(
            farmer=user, farm=target_farm, status__in=[FarmAction.Status.PENDING],
            suggested_date__lt=today - timedelta(days=EXPIRE_AFTER_DAYS),
        ).update(status=FarmAction.Status.EXPIRED, decided_at=timezone.now())

        seen = set()
        for rule in RULES:
            try:
                produced = rule(ctx) or []
            except Exception:  # pragma: no cover - a broken rule must not kill the plan
                logger.exception("Planner rule %s failed for farm %s", rule.__name__, target_farm.pk)
                continue
            for raw in produced:
                if not raw or raw["key"] in seen:
                    continue
                seen.add(raw["key"])
                data = _build_action(ctx, raw)
                key_crop = data["crop"].pk if data["crop"] else None
                existing = FarmAction.objects.filter(
                    farmer=user, farm=target_farm, rule_key=data["rule_key"],
                    crop_id=key_crop,
                ).order_by("-generated_at").first()
                if existing is None and key_crop is not None:
                    # A farm-wide suggestion of the same rule is adopted rather than duplicated,
                    # so scoping a plan to one crop never shows the same advice twice.
                    existing = FarmAction.objects.filter(
                        farmer=user, farm=target_farm, rule_key=data["rule_key"],
                        crop__isnull=True,
                    ).order_by("-generated_at").first()
                    if existing is not None and existing.status in OPEN_STATUSES:
                        existing.crop = data["crop"]

                if existing is not None and existing.status == FarmAction.Status.DISMISSED:
                    age_days = (today - existing.decided_at.date()).days if existing.decided_at else None
                    if age_days is None or age_days <= DISMISSED_TTL_DAYS:
                        suppressed_dismissed.append({
                            "rule_key": existing.rule_key, "title": existing.title,
                            "dismissed_on": existing.decided_at.date().isoformat()
                            if existing.decided_at else None,
                            "reason": existing.decision_note, "farm": target_farm.pk,
                        })
                        continue

                if existing is not None and existing.status in OPEN_STATUSES:
                    # refresh the evidence, keep the farmer's decision and their schedule
                    for field in ("title", "reason", "detail", "supporting_data", "source_tables",
                                  "priority", "task_type", "link", "method", "method_label",
                                  "confidence", "confidence_reason", "warning", "data_as_of",
                                  "is_stale", "staleness_note", "cost_min", "cost_max",
                                  "cost_basis", "cost_unavailable_reason", "currency",
                                  "outcome_context", "timing_note"):
                        setattr(existing, field, data[field])
                    existing.suggested_date = data["suggested_date"]
                    existing.rule_version = RULE_VERSION
                    existing.generated_at = timezone.now()
                    existing.save()
                    refreshed += 1
                    suppressed_open.append(existing)
                    continue

                action = FarmAction.objects.create(**data)
                created.append(action)

        # A suggestion whose underlying condition has gone away stops being a suggestion:
        # the soil was corrected, the schedule was completed, the listing was published.
        expired += FarmAction.objects.filter(
            farmer=user, farm=target_farm,
            status__in=[FarmAction.Status.PENDING, FarmAction.Status.SCHEDULED],
        ).exclude(rule_key__in=seen).update(
            status=FarmAction.Status.EXPIRED, decided_at=timezone.now())

    actions = list(FarmAction.objects.filter(
        farmer=user, status__in=list(OPEN_STATUSES),
    ).filter(Q(farm__in=farms)).select_related("farm", "crop", "task").order_by(
        "priority_rank", "suggested_date", "-generated_at"))
    return {
        "generated_at": timezone.now(),
        "date": today,
        "rule_version": RULE_VERSION,
        "farm": farm.pk if farm else None,
        "farm_name": farm.name if farm else None,
        "crop": crop.pk if crop else None,
        "crop_name": crop.crop_name if crop else None,
        "scope": (farm.name if farm else "all your farms"),
        "counts": {
            "open": len(actions),
            "newly_created": len(created),
            "refreshed": refreshed,
            "carried_forward": len(suppressed_open),
            "suppressed_dismissed": len(suppressed_dismissed),
            "expired": expired,
        },
        "actions": actions,
        "data_gaps": gaps,
        "suppressed": suppressed_dismissed,
        "priority_order": ["high", "medium", "low"],
    }


def plan(user, farm=None, crop=None, status=None, today=None):
    """The read-only view: stored open actions plus the gaps computed live. Writes nothing."""
    from action_planner.models import FarmAction

    today = today or _today(user)
    qs = FarmAction.objects.filter(farmer=user)
    if farm is not None:
        qs = qs.filter(farm=farm)
    if crop is not None:
        qs = qs.filter(Q(crop=crop) | Q(crop__isnull=True))
    if status:
        wanted = status.split(",")
        qs = qs.filter(status__in=wanted)
    else:
        qs = qs.filter(status__in=list(OPEN_STATUSES))
    actions = list(qs.select_related("farm", "crop", "task").order_by(
        "priority_rank", "suggested_date", "-generated_at"))
    gaps = []
    for target in ([farm] if farm else list(owned_farms(user))):
        ctx = build_context(user, target,
                            crop if (crop and crop.farm_id == target.pk) else None, today)
        gaps.extend(ctx["gaps"])
    return {
        "generated_at": timezone.now(),
        "date": today,
        "rule_version": RULE_VERSION,
        "farm": farm.pk if farm else None,
        "farm_name": farm.name if farm else None,
        "scope": farm.name if farm else "all your farms",
        "counts": {
            "open": len(actions),
            "high": sum(1 for a in actions if a.priority == "high"),
            "awaiting_your_decision": sum(1 for a in actions if a.status == "pending"),
            "scheduled": sum(1 for a in actions if a.status == "scheduled"),
            "accepted": sum(1 for a in actions if a.status == "accepted"),
        },
        "actions": actions,
        "data_gaps": gaps,
        "is_empty": not actions,
    }


def list_actions(user, farm=None, crop=None, status=None):
    from action_planner.models import FarmAction

    qs = FarmAction.objects.filter(farmer=user)
    if farm is not None:
        qs = qs.filter(farm=farm)
    if crop is not None:
        qs = qs.filter(Q(crop=crop) | Q(crop__isnull=True))
    if status:
        qs = qs.filter(status__in=status.split(","))
    return qs.select_related("farm", "crop", "task").order_by(
        "priority_rank", "suggested_date", "-generated_at")


def get_action(user, action_id):
    """Return the caller's own action, or None - a foreign id is None, so the view answers 404."""
    from action_planner.models import FarmAction

    try:
        pk = int(str(action_id).strip())
    except (TypeError, ValueError):
        return None
    return FarmAction.objects.filter(pk=pk, farmer=user).select_related(
        "farm", "crop", "task").first()


# ------------------------------------------------------------------- decision transitions


def _task_type_for(action):
    from calendar_tasks.models import FarmTask

    allowed = {value for value, _label in FarmTask.TaskType.choices}
    return action.task_type if action.task_type in allowed else FarmTask.TaskType.OTHER


def _priority_for(action):
    from calendar_tasks.models import FarmTask

    allowed = {value for value, _label in FarmTask.Priority.choices}
    return action.priority if action.priority in allowed else FarmTask.Priority.MEDIUM


def _overdue_source_task(user, action):
    """The calendar task a `task.overdue.*` suggestion was read from.

    Accepting that suggestion means "deal with this overdue job now", so it re-dates the farmer's
    own task instead of creating a second copy of the same work.
    """
    from calendar_tasks.models import FarmTask

    if not action.rule_key.startswith("task.overdue."):
        return None
    task_id = (action.supporting_data or {}).get("task_id")
    if not task_id:
        return None
    return FarmTask.objects.filter(pk=task_id, farmer=user).exclude(
        status=FarmTask.Status.COMPLETED).first()


@transaction.atomic
def accept(user, action, due_date=None, note=""):
    """Turn an accepted action into a real calendar task, in one transaction.

    The task is an ordinary `FarmTask`, so it shows up on /tasks, in the dashboard and in the
    copilot checklist exactly like a hand-written one. `source_action` is the link back.
    """
    from calendar_tasks.models import FarmTask
    from action_planner.models import FarmAction
    from notifications.services import notify

    if action is None:
        raise PlannerError("not_found", "No such action for this account.", 404)
    locked = FarmAction.objects.select_for_update().filter(pk=action.pk, farmer=user).first()
    if locked is None:
        raise PlannerError("not_found", "No such action for this account.", 404)
    if locked.status == FarmAction.Status.ACCEPTED:
        raise PlannerError(
            "already_accepted",
            "This action is already accepted"
            + (f" as task #{locked.task_id}." if locked.task_id else "."), 409)
    if locked.status == FarmAction.Status.DISMISSED:
        raise PlannerError("already_dismissed",
                           "This action was dismissed. Reopen it first if you changed your mind.", 409)

    due = _as_date(due_date) or locked.scheduled_for or locked.suggested_date or _today(user)
    if due < _today(user):
        raise PlannerError("date_in_past",
                           f"The task date {due.isoformat()} is in the past; pick today or later.", 400)
    description = _task_description(locked)
    reactivated = _overdue_source_task(user, locked)
    if reactivated is not None:
        reactivated.due_date = due
        reactivated.save(update_fields=["due_date", "updated_at"])
        task = reactivated
    else:
        task = FarmTask.objects.create(
            farmer=user, farm=locked.farm, crop=locked.crop,
            title=locked.title[:200], description=description,
            task_type=_task_type_for(locked), due_date=due, priority=_priority_for(locked),
            status=FarmTask.Status.PENDING,
        )
    locked.task = task
    locked.status = FarmAction.Status.ACCEPTED
    locked.decided_at = timezone.now()
    locked.decision_note = (note or "").strip()[:2000]
    locked.save()
    notify(user, title="Action accepted and scheduled",
           message=f"'{locked.title}' is now due {due.isoformat()}."
                   if reactivated is not None
                   else f"'{locked.title}' is now a task due {due.isoformat()}.",
           category="planner", link="/tasks")
    locked.refresh_from_db()
    return locked


def _task_description(action):
    """The task carries the reasoning, so it stays useful after the plan view is gone."""
    parts = [f"From the AgriSathi action planner (rule {action.rule_key}, rulebook {RULE_VERSION})."]
    if action.reason:
        parts.append(f"Why: {action.reason}")
    if action.detail:
        parts.append(f"What to do: {action.detail}")
    if action.has_cost_band:
        parts.append(f"Cost, from your own ledger ({action.cost_basis}): "
                     f"Rs {action.cost_min} - Rs {action.cost_max}.")
    elif action.cost_unavailable_reason:
        parts.append(f"Cost: not estimable - {action.cost_unavailable_reason}")
    if action.warning:
        parts.append(f"Caution: {action.warning}")
    if action.supporting_data:
        shown = "; ".join(f"{key.replace('_', ' ')} = {value}"
                          for key, value in list(action.supporting_data.items())[:8])
        parts.append(f"Your records behind it: {shown}")
    parts.append(f"Confidence: {action.get_confidence_display()} ({action.confidence_reason})")
    return "\n".join(parts)[:4000]


@transaction.atomic
def dismiss(user, action, reason=""):
    from action_planner.models import FarmAction

    if action is None:
        raise PlannerError("not_found", "No such action for this account.", 404)
    locked = FarmAction.objects.select_for_update().filter(pk=action.pk, farmer=user).first()
    if locked is None:
        raise PlannerError("not_found", "No such action for this account.", 404)
    if locked.status == FarmAction.Status.ACCEPTED and locked.task_id:
        raise PlannerError("already_accepted",
                           "This action already created a task. Cancel the task instead.", 409)
    locked.status = FarmAction.Status.DISMISSED
    locked.decided_at = timezone.now()
    locked.decision_note = (reason or "").strip()[:2000]
    locked.save()
    locked.refresh_from_db()
    return locked


@transaction.atomic
def schedule(user, action, when, note=""):
    from action_planner.models import FarmAction

    if action is None:
        raise PlannerError("not_found", "No such action for this account.", 404)
    locked = FarmAction.objects.select_for_update().filter(pk=action.pk, farmer=user).first()
    if locked is None:
        raise PlannerError("not_found", "No such action for this account.", 404)
    if locked.status == FarmAction.Status.DISMISSED:
        raise PlannerError("already_dismissed", "This action was dismissed.", 409)
    date_value = _as_date(when)
    if date_value is None:
        raise PlannerError("invalid_date", "Provide a date in YYYY-MM-DD format.", 400)
    if date_value < _today(user):
        raise PlannerError("date_in_past", "A scheduled date cannot be in the past.", 400)
    locked.status = FarmAction.Status.SCHEDULED
    locked.scheduled_for = date_value
    locked.decided_at = timezone.now()
    if note:
        locked.decision_note = str(note).strip()[:2000]
    locked.save()
    locked.refresh_from_db()
    return locked


@transaction.atomic
def reopen(user, action):
    """Bring a dismissed or expired suggestion back to 'suggested'."""
    from action_planner.models import FarmAction

    if action is None:
        raise PlannerError("not_found", "No such action for this account.", 404)
    locked = FarmAction.objects.select_for_update().filter(pk=action.pk, farmer=user).first()
    if locked is None:
        raise PlannerError("not_found", "No such action for this account.", 404)
    if locked.status == FarmAction.Status.ACCEPTED:
        raise PlannerError("already_accepted",
                           "This action is accepted and has a task. Complete or cancel the task.", 409)
    locked.status = FarmAction.Status.PENDING
    locked.decision_note = ""
    locked.decided_at = None
    locked.scheduled_for = None
    locked.save()
    locked.refresh_from_db()
    return locked


@transaction.atomic
def record_outcome(user, action, outcome, note=""):
    """Record what actually happened - the only input step 10 of the brief uses."""
    from action_planner.models import FarmAction
    from notifications.services import notify

    if action is None:
        raise PlannerError("not_found", "No such action for this account.", 404)
    locked = FarmAction.objects.select_for_update().filter(pk=action.pk, farmer=user).first()
    if locked is None:
        raise PlannerError("not_found", "No such action for this account.", 404)
    if locked.status != FarmAction.Status.ACCEPTED:
        raise PlannerError("not_accepted",
                           "Only an accepted action can be scored; accept it first.", 409)
    if locked.task_id and locked.task.completed_at is None:
        raise PlannerError("task_open",
                           "The task from this action is not completed yet. Complete it on the "
                           "tasks page, then record the outcome.", 409)
    allowed = {value for value, _label in FarmAction.Outcome.choices}
    if outcome not in allowed:
        raise PlannerError("invalid_outcome",
                           f"Outcome must be one of: {', '.join(sorted(allowed))}.", 400)
    locked.outcome = outcome
    locked.outcome_note = (note or "").strip()[:2000]
    locked.outcome_recorded_at = timezone.now()
    locked.save()
    notify(user, title="Outcome recorded",
           message=f"'{locked.title}' marked as {locked.get_outcome_display().lower()}. The next "
                   "plan will quote it.",
           category="planner", link="/planner")
    locked.refresh_from_db()
    return locked


# --------------------------------------------------------------------------- readouts


def sources(user, farm):
    """Transparency panel: the tables the planner reads, the rows it found, and what it cannot read."""
    from calendar_tasks.models import FarmTask
    from crops.models import Crop
    from disease_detection.models import Prediction
    from farm_finance.models import Transaction
    from irrigation.models import IrrigationSchedule
    from soil.models import SoilTest
    from weather.models import WeatherAlert, WeatherRecord

    today = _today(user)
    rows = []

    def add(source, label, table, count, as_of, uses, link):
        rows.append({"source": source, "label": label, "table": table, "count": count,
                     "as_of": _jsonable(as_of), "used_for": uses, "link": link})

    farm_ids = list(owned_farms(user).values_list("pk", flat=True))
    scoped = {"farm__in": farm_ids} if farm is None else {"farm": farm}
    add("soil", "Soil tests", "soil_soiltest",
        SoilTest.objects.filter(**scoped).count(),
        SoilTest.objects.filter(**scoped).values_list("test_date", flat=True).first(),
        "every nutrient, pH and salinity action", "/soil")
    add("crops", "Crop records", "crops_crop",
        Crop.objects.filter(**scoped).count(),
        None, "growth stage, harvest window, listing and lot prompts", "/crops")
    add("weather", "Cached forecasts", "weather_weatherrecord",
        WeatherRecord.objects.filter(**scoped).count(),
        WeatherRecord.objects.filter(**scoped).values_list("fetched_at", flat=True).first(),
        "rain, heat, frost and wind actions (fresh cache only)", "/weather")
    add("weather_alerts", "Generated alerts", "weather_weatheralert",
        WeatherAlert.objects.filter(**scoped).count(), None,
        "the same alert rows the alerts page shows", "/alerts")
    add("irrigation", "Irrigation schedules", "irrigation_irrigationschedule",
        IrrigationSchedule.objects.filter(farmer=user, **({} if farm is None else {"farm": farm})).count(),
        None, "due-and-overdue watering actions", "/irrigation")
    add("calendar_tasks", "Tasks", "calendar_tasks_farmtask",
        FarmTask.objects.filter(farmer=user, **({} if farm is None else {"farm": farm})).count(),
        None, "overdue-task actions and the task an accepted action becomes", "/tasks")
    expense_count = Transaction.objects.filter(
        farmer=user, type="expense", date__gte=today - timedelta(days=FINANCE_WINDOW_DAYS)
    ).filter(Q(farm__in=farm_ids) if farm is None else Q(farm=farm)).count()
    add("farm_finance", "Ledger expenses", "farm_finance_transaction", expense_count,
        Transaction.objects.filter(farmer=user, type="expense").values_list("date", flat=True).first(),
        "cost ranges - and only from these rows", "/finance")
    add("disease_detection", "Photo analyses", "disease_detection_prediction",
        Prediction.objects.filter(farmer=user).count(),
        Prediction.objects.filter(farmer=user).values_list("created_at", flat=True).first(),
        "expert escalation when an analysis produced no diagnosis", "/disease-detection")
    add("action_planner", "Your decisions and outcomes", "action_planner_farmaction",
        _count_safe("FarmAction", user), None,
        "what the plan says about something you already tried", "/planner")
    return {
        "read_scope": "Only rows belonging to this account are read. No other farmer's data "
                      "influences a plan.",
        "never_reads": ["other users' rows", "community posts", "private consultation threads",
                        "raw assistant transcripts", "live weather or market APIs"],
        "does_not_do": ["no soil sensor, satellite or drone feed",
                        "no live mandi price unless MARKET_DATA_API_KEY is configured",
                        "no plant-disease classifier unless one is installed in "
                        "ai_engine/disease_detection/artifacts/",
                        "no retraining - recorded outcomes change rule wording only"],
        "windows": {"soil_fresh_days": SOIL_FRESH_DAYS, "soil_expired_days": SOIL_EXPIRED_DAYS,
                    "weather_fresh_hours": WEATHER_FRESH_HOURS,
                    "harvest_lookahead_days": HARVEST_LOOKAHEAD_DAYS,
                    "ledger_quiet_days": LEDGER_QUIET_DAYS,
                    "cost_lookback_days": FINANCE_WINDOW_DAYS,
                    "outcome_lookback_days": OUTCOME_RECENT_DAYS},
        "sources": rows,
    }


def _count_safe(model_name, user):
    from action_planner.models import FarmAction

    return FarmAction.objects.filter(farmer=user).count()


def outcome_report(user, farm=None):
    """Step 10's readout: what was suggested, accepted, done and scored - as your own rows."""
    from action_planner.models import FarmAction

    qs = FarmAction.objects.filter(farmer=user)
    if farm is not None:
        qs = qs.filter(farm=farm)
    rows = list(qs.select_related("task", "farm"))
    per_rule = {}
    for action in rows:
        bucket = per_rule.setdefault(action.rule_key, {
            "rule_key": action.rule_key, "titles": set(), "suggested": 0, "accepted": 0,
            "dismissed": 0, "tasks_completed": 0, "outcomes": {}, "farm_names": set(),
        })
        bucket["titles"].add(action.title)
        bucket["farm_names"].add(action.farm.name)
        bucket["suggested"] += 1
        if action.status == FarmAction.Status.ACCEPTED:
            bucket["accepted"] += 1
        if action.status == FarmAction.Status.DISMISSED:
            bucket["dismissed"] += 1
        if action.task_id and action.task.completed_at:
            bucket["tasks_completed"] += 1
        if action.outcome:
            bucket["outcomes"][action.outcome] = bucket["outcomes"].get(action.outcome, 0) + 1
    rules = [{
        "rule_key": bucket["rule_key"],
        "titles": sorted(bucket["titles"])[:3],
        "sample_title": sorted(bucket["titles"])[0] if bucket["titles"] else bucket["rule_key"],
        "farms": sorted(bucket["farm_names"]),
        "suggested": bucket["suggested"], "accepted": bucket["accepted"],
        "dismissed": bucket["dismissed"], "tasks_completed": bucket["tasks_completed"],
        "outcomes": bucket["outcomes"],
        "acceptance_rate": round(bucket["accepted"] / bucket["suggested"], 3) if bucket["suggested"] else None,
    } for bucket in per_rule.values()]
    rules.sort(key=lambda row: (-row["outcomes"].get("improved", 0), -row["suggested"]))
    decided = sum(1 for row in rows if row.status in ("accepted", "dismissed"))
    scored = [row for row in rows if row.outcome]
    return {
        "generated_at": timezone.now(),
        "scope": farm.name if farm else "all your farms",
        "totals": {
            "suggested": len(rows),
            "accepted": sum(1 for row in rows if row.status == "accepted"),
            "dismissed": sum(1 for row in rows if row.status == "dismissed"),
            "awaiting_decision": sum(1 for row in rows if row.status == "pending"),
            "scheduled": sum(1 for row in rows if row.status == "scheduled"),
            "expired": sum(1 for row in rows if row.status == "expired"),
            "tasks_completed": sum(1 for row in rows if row.task_id and row.task.completed_at),
            "outcomes_recorded": len(scored),
            "decision_rate": round(decided / len(rows), 3) if rows else None,
        },
        "outcome_totals": {
            outcome: sum(1 for row in scored if row.outcome == outcome)
            for outcome in _outcome_values()
        },
        "by_rule": rules,
        "recent_outcomes": [{
            "action_id": row.pk, "title": row.title, "farm": row.farm.name,
            "crop": row.crop.crop_name if row.crop else None,
            "outcome": row.outcome, "outcome_label": row.get_outcome_display(),
            "note": row.outcome_note,
            "recorded_on": row.outcome_recorded_at.date().isoformat() if row.outcome_recorded_at else None,
            "task_completed": row.task.completed_at.date().isoformat()
            if (row.task and row.task.completed_at) else None,
        } for row in sorted(scored, key=lambda row: row.outcome_recorded_at, reverse=True)[:20]],
        "note": "Every figure here is a count over this account's own FarmAction and FarmTask "
                "rows. The planner does not claim its suggestions improve - it shows what you "
                "recorded.",
    }


def _outcome_values():
    from action_planner.models import FarmAction

    return [value for value, _label in FarmAction.Outcome.choices]
