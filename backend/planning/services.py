"""Planning writes: projections, risk-flag refreshes, transitions, harvest records.

Views never touch the ORM for mutations; everything here runs under
``@transaction.atomic`` with the project's ``_lock`` / ``select_for_update`` pattern
(see ``support/services.py``).

The honesty contract for this module:

* ``compute_projection`` only ever multiplies the farmer's own inputs, reads the farmer's
  own ``HarvestEntry`` rows for a band, and reads the farm's own ledger through
  ``analytics.services.ledger_queryset`` / ``totals`` - so a projection's cost figure is
  by construction identical to what the analytics workspace reports for the same rows.
* When there are fewer than two comparable harvest records the band is a fixed, clearly
  labelled ``assumed-inputs`` +/-20% band with ``confidence: "low"`` and a stated
  ``reason``. We never claim a model produced anything.
* ``refresh_risk_flags`` turns real evidence rows into flags and nothing else: no
  evidence, no flag, and the refresh dedupes on ``(source, title, plan, farm)`` so a
  second call creates zero new rows.
"""
from decimal import Decimal, ROUND_HALF_UP
from datetime import timedelta

from django.db import connection, transaction
from django.db.models import Count, Exists, OuterRef, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import Role
from accounts.services import has_role, is_platform_admin
from analytics.services import ledger_queryset, totals
from calendar_tasks.models import FarmTask
from crops.models import Crop
from farm_finance.models import Transaction
from field_operations.models import CropObservation
from farms.models import Farm
from irrigation.models import IrrigationEvent, IrrigationSchedule
from planning.models import HarvestEntry, RiskFlag, SeasonPlan
from weather.models import WeatherAlert

Q3 = Decimal("0.001")
Q2 = Decimal("0.01")
Q1 = Decimal("0.1")

#: Fixed band used when the farmer has no comparable harvest history (>=2 records).
#: It is arithmetic on the farmer's own assumption, labelled `assumed-inputs`.
ASSUMED_LOW_FACTOR = Decimal("0.80")
ASSUMED_HIGH_FACTOR = Decimal("1.20")

#: How many comparable harvest records the low/high band needs before it stops being
#: an assumption. Deterministic and documented - not a model threshold.
MIN_HISTORY_RECORDS = 2
#: Comparable plans with this many distinct history ratios earn `high` confidence.
HIGH_CONFIDENCE_RATIO_PLANS = 4

#: Field observations older than this do not raise a fresh flag.
OBSERVATION_WINDOW_DAYS = 30
#: An irrigation schedule this many days past due without a completion is `high`.
IRRIGATION_HIGH_AFTER_DAYS = 3

#: Legal plan-status graph. `closed` is terminal: a closed plan is the farmer's history.
PLAN_TRANSITIONS = {
    SeasonPlan.Status.DRAFT: {SeasonPlan.Status.ACTIVE},
    SeasonPlan.Status.ACTIVE: {SeasonPlan.Status.CLOSED},
    SeasonPlan.Status.CLOSED: set(),
}

#: Legal risk-flag graph. Refresh never rewrites a status; only people do.
RISK_TRANSITIONS = {
    RiskFlag.Status.OPEN: {RiskFlag.Status.ACKNOWLEDGED, RiskFlag.Status.RESOLVED},
    RiskFlag.Status.ACKNOWLEDGED: {RiskFlag.Status.RESOLVED},
    RiskFlag.Status.RESOLVED: set(),
}

WEATHER_SEVERITY = {
    WeatherAlert.Severity.HIGH: RiskFlag.Severity.HIGH,
    WeatherAlert.Severity.MEDIUM: RiskFlag.Severity.WATCH,
    WeatherAlert.Severity.LOW: RiskFlag.Severity.INFO,
}
TASK_PRIORITY_SEVERITY = {
    FarmTask.Priority.HIGH: RiskFlag.Severity.HIGH,
    FarmTask.Priority.MEDIUM: RiskFlag.Severity.WATCH,
    FarmTask.Priority.LOW: RiskFlag.Severity.INFO,
}
OBSERVATION_CATEGORY = {
    CropObservation.ObservationType.PEST: RiskFlag.Category.PEST,
    CropObservation.ObservationType.DISEASE: RiskFlag.Category.PEST,
    CropObservation.ObservationType.WATER: RiskFlag.Category.WATER,
    CropObservation.ObservationType.NUTRIENT: RiskFlag.Category.OPERATION,
    CropObservation.ObservationType.GROWTH: RiskFlag.Category.OPERATION,
    CropObservation.ObservationType.OTHER: RiskFlag.Category.OPERATION,
}


def _lock(model, **kwargs):
    qs = model.objects.filter(**kwargs)
    if connection.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs


def _q(value, digits=Q2):
    if value is None:
        return None
    return Decimal(value).quantize(digits, rounding=ROUND_HALF_UP)


def _plan_for_actor(pk, actor):
    plan = _lock(SeasonPlan, pk=pk).select_related("farm", "farmer").first()
    if plan is None:
        raise ValidationError({"plan": "No season plan with that id."})
    assert_plan_manageable(actor, plan)
    return plan


def assert_plan_manageable(actor, plan):
    """Only the plan's farmer may write to it (admins get read oversight, not writes)."""
    if getattr(actor, "pk", None) is None:
        raise PermissionDenied("Sign in to work with season plans.")
    if not has_role(actor, Role.FARMER) and not is_platform_admin(actor):
        raise PermissionDenied(
            "The Farmer workspace is not enabled on your account, so you cannot change "
            "season plans.")
    if plan.farmer_id != actor.pk:
        raise PermissionDenied("This season plan belongs to another account.")


def may_manage_plan(user, plan):
    """Same rule the service enforces - the serializer reads its answer from here."""
    return bool(getattr(user, "pk", None)) and plan.farmer_id == user.pk \
        and plan.status != SeasonPlan.Status.CLOSED


def may_compute_plan(user, plan):
    return bool(getattr(user, "pk", None)) and plan.farmer_id == user.pk


def may_manage_flag(user, flag):
    owner = flag.farmer
    return bool(getattr(user, "pk", None)) and owner is not None and owner.pk == user.pk


# ------------------------------------------------------------------ plan CRUD


@transaction.atomic
def create_plan(*, actor, data):
    """Create a plan for the actor. The farmer's assumption is required, never guessed."""
    farm = data.get("farm")
    if farm is None:
        raise ValidationError({"farm": "A season plan always belongs to one of your farms."})
    if is_platform_admin(actor) and not has_role(actor, "farmer"):
        farmer = farm.owner  # admin oversight write lands on the farm's own farmer
    else:
        if farm.owner_id != actor.pk:
            raise PermissionDenied(f"{farm.name} belongs to another account.")
        farmer = actor
    plan = SeasonPlan.objects.create(
        farmer=farmer, farm=farm,
        crop_name=data["crop_name"], variety=data.get("variety", ""),
        season=data.get("season", SeasonPlan.Season.KHARIF),
        area_hectares=data["area_hectares"],
        sown_date=data.get("sown_date"), expected_harvest_date=data.get("expected_harvest_date"),
        assumed_yield_q_per_ha=data["assumed_yield_q_per_ha"],
        budget_cost=data.get("budget_cost"),
        expected_price_per_quintal=data.get("expected_price_per_quintal"),
        status=SeasonPlan.Status.DRAFT, notes=data.get("notes", ""),
    )
    return plan


@transaction.atomic
def update_plan(*, actor, plan_id, data):
    plan = _plan_for_actor(plan_id, actor)
    if not plan.is_editable:
        raise ValidationError({
            "status": "This plan is closed. Reopen is not offered - a closed plan is "
                      "history, and its projection stays as it was computed."
        })
    for field, value in data.items():
        setattr(plan, field, value)
    plan.save()
    return plan


@transaction.atomic
def delete_plan(*, actor, plan_id):
    plan = _plan_for_actor(plan_id, actor)
    plan.delete()
    return True


@transaction.atomic
def transition_plan(*, actor, plan_id, target):
    """Move along PLAN_TRANSITIONS on a locked row; illegal moves are 400s."""
    plan = _plan_for_actor(plan_id, actor)
    if target not in PLAN_TRANSITIONS[plan.status]:
        raise ValidationError({
            "status": f"Cannot move this plan from '{plan.status}' to '{target}'."
        })
    plan.status = target
    plan.save(update_fields=["status", "updated_at"])
    return plan


def activate_plan(*, actor, plan_id):
    return transition_plan(actor=actor, plan_id=plan_id, target=SeasonPlan.Status.ACTIVE)


def close_plan(*, actor, plan_id):
    return transition_plan(actor=actor, plan_id=plan_id, target=SeasonPlan.Status.CLOSED)


# ------------------------------------------------------------------ harvest entries


def _entry_for_actor(entry_id, actor):
    entry = _lock(HarvestEntry, pk=entry_id).select_related("plan", "plan__farm").first()
    if entry is None:
        raise ValidationError({"id": "No harvest entry with that id."})
    assert_plan_manageable(actor, entry.plan)
    return entry


@transaction.atomic
def create_harvest_entry(*, actor, data):
    plan = data["plan"]
    assert_plan_manageable(actor, plan)
    return HarvestEntry.objects.create(
        plan=plan, recorded_on=data.get("recorded_on") or timezone.localdate(),
        quantity_quintal=data["quantity_quintal"], moisture_percent=data.get("moisture_percent"),
        sold_price_per_quintal=data.get("sold_price_per_quintal"),
        buyer_name=data.get("buyer_name", ""), note=data.get("note", ""),
    )


@transaction.atomic
def update_harvest_entry(*, actor, entry_id, data):
    entry = _entry_for_actor(entry_id, actor)
    for field, value in data.items():
        setattr(entry, field, value)
    entry.save()
    return entry


@transaction.atomic
def delete_harvest_entry(*, actor, entry_id):
    _entry_for_actor(entry_id, actor).delete()
    return True


# ------------------------------------------------------------------ projection


def _history_ratios(plan):
    """(ratios, record_count) from the farmer's own comparable harvest history.

    A ratio is one comparable plan's actual gathered quintals over its own
    area x assumed-yield plan, i.e. actual/assumed. "Comparable" = same farmer,
    same crop name (case-insensitive), excluding this plan.
    """
    rows = (
        HarvestEntry.objects
        .filter(plan__farmer_id=plan.farmer_id, plan__crop_name__iexact=plan.crop_name)
        .exclude(plan_id=plan.pk)
        .values("plan_id", "plan__area_hectares", "plan__assumed_yield_q_per_ha")
        .annotate(actual=Coalesce(Sum("quantity_quintal"), Decimal("0")), records=Count("id"))
    )
    ratios = []
    records = 0
    for row in rows:
        records += row["records"]
        expected = (row["plan__area_hectares"] or Decimal("0")) * \
                   (row["plan__assumed_yield_q_per_ha"] or Decimal("0"))
        if expected > 0:
            ratios.append(Decimal(row["actual"]) / expected)
    return ratios, records


def _ledger_cost(plan):
    """Expense total from the same analytics helper the Finance workspace uses.

    Returns (cost, cost_reason). No date bound on the plan means no honest ledger
    window, so we return None with a reason instead of inventing one.
    """
    date_from = plan.sown_date
    date_to = plan.expected_harvest_date
    if date_from is None and date_to is None:
        return None, ("This plan has neither a sown date nor an expected harvest date, "
                      "so there is no window to scope the farm's ledger expenses.")
    if date_to is None:
        date_to = timezone.localdate()
    qs = ledger_queryset(Transaction, plan.farmer, date_from=date_from, date_to=date_to,
                        farm=plan.farm_id)
    return totals(qs)["expense"], None


@transaction.atomic
def compute_projection(*, plan_id, actor=None):
    """Compute and persist the projection snapshot; returns the projection dict."""
    plan = _lock(SeasonPlan, pk=plan_id).select_related("farm", "farmer").first()
    if plan is None:
        raise ValidationError({"plan": "No season plan with that id."})
    if actor is not None:
        assert_plan_manageable(actor, plan)
    return _compute_and_store(plan)


def _compute_and_store(plan):
    expected = _q(plan.expected_total_q, Q3)
    ratios, records = _history_ratios(plan)

    if len(ratios) >= MIN_HISTORY_RECORDS:
        basis = SeasonPlan.Basis.HARVEST_HISTORY
        low_factor, high_factor = min(ratios), max(ratios)
        confidence = (SeasonPlan.Confidence.HIGH if len(ratios) >= HIGH_CONFIDENCE_RATIO_PLANS
                      else SeasonPlan.Confidence.MEDIUM)
        reason = ""
        assumptions = [
            f"Expected total = your area {plan.area_hectares} ha x your assumption "
            f"{plan.assumed_yield_q_per_ha} q/ha. Both numbers are yours.",
            f"Low/high band comes from your own {records} comparable harvest records "
            f"across {len(ratios)} past plan(s) of {plan.crop_name}: actual/assumed "
            f"ratios ranged {low_factor.quantize(Q1)}x to {high_factor.quantize(Q1)}x.",
            "This is arithmetic over your records, not a trained model; a normal season "
            "outside your recorded ratios is still possible.",
        ]
    else:
        basis = SeasonPlan.Basis.ASSUMED_INPUTS
        low_factor, high_factor = ASSUMED_LOW_FACTOR, ASSUMED_HIGH_FACTOR
        confidence = SeasonPlan.Confidence.LOW
        reason = (
            "No comparable harvest history yet." if records == 0 else
            f"Only {records} comparable harvest record(s) across {len(ratios)} comparable "
            f"plan(s); a spread needs at least {MIN_HISTORY_RECORDS}."
        ) + (f" The {plan.crop_name} projection band below is a fixed +/-20% around your "
             f"own assumed yield, labelled assumed-inputs - not a model output.")
        assumptions = [
            f"Expected total = your area {plan.area_hectares} ha x your assumption "
            f"{plan.assumed_yield_q_per_ha} q/ha. Both numbers are entered by you; "
            f"AgriSathi never guesses a yield.",
            "Low/high band is a fixed -20%/+20% placeholder because there is no "
            "comparable harvest history to spread it from.",
            "Costs are only what you recorded in the finance ledger for this farm inside "
            "the plan's date window; unrecorded spend is honestly absent.",
        ]

    low = _q(expected * low_factor, Q3)
    high = _q(expected * high_factor, Q3)
    cost, cost_reason = _ledger_cost(plan)

    if plan.expected_price_per_quintal is not None:
        revenue = _q(expected * plan.expected_price_per_quintal, Q2)
        revenue_reason = None
    else:
        revenue = None
        revenue_reason = ("No expected price per quintal was entered on this plan, so "
                          "revenue and margin are reported as null.")
    margin = _q(revenue - cost, Q2) if (revenue is not None and cost is not None) else None

    computed_at = timezone.now()
    plan.projected_total_q = expected
    plan.projected_low_q = low
    plan.projected_high_q = high
    plan.projected_cost = cost
    plan.projected_revenue = revenue
    plan.projected_margin = margin
    plan.basis = basis
    plan.confidence = confidence
    plan.assumptions = assumptions
    plan.projection_reason = reason
    plan.projection_notes = {"cost_reason": cost_reason, "revenue_reason": revenue_reason}
    plan.history_count = records
    plan.computed_at = computed_at
    plan.save(update_fields=[
        "projected_total_q", "projected_low_q", "projected_high_q", "projected_cost",
        "projected_revenue", "projected_margin", "basis", "confidence", "assumptions",
        "projection_reason", "projection_notes", "history_count", "computed_at", "updated_at",
    ])
    return projection_payload(plan)


def projection_payload(plan):
    """The persisted snapshot as one JSON object - the shape the pages and dashboards read."""
    if plan.computed_at is None:
        return None
    notes = plan.projection_notes or {}
    return {
        "expected_total_q": plan.projected_total_q,
        "low_q": plan.projected_low_q,
        "high_q": plan.projected_high_q,
        "cost": plan.projected_cost,
        "cost_reason": notes.get("cost_reason"),
        "revenue_expected": plan.projected_revenue,
        "revenue_reason": notes.get("revenue_reason"),
        "margin_expected": plan.projected_margin,
        "budget_cost": plan.budget_cost,
        "history_count": plan.history_count,
        "basis": plan.basis,
        "basis_display": plan.get_basis_display() if plan.basis else None,
        "confidence": plan.confidence,
        "confidence_display": plan.get_confidence_display() if plan.confidence else None,
        "assumptions": plan.assumptions or [],
        "reason": plan.projection_reason or None,
        "computed_at": plan.computed_at,
    }


# ------------------------------------------------------------------ plan vs actual


def compare_plan_vs_actual(plan):
    """Variance is null - with a stated reason - until a real harvest entry exists."""
    expected = _q(plan.expected_total_q, Q3)
    result = {
        "expected_total_q": expected,
        "actual_total_q": None,
        "variance_q": None,
        "variance_percent": None,
        "revenue_recorded": None,
        "reason": "No harvest entries recorded for this plan yet, so variance stays null. "
                  "AgriSathi will not turn an assumption into an actual.",
        "computed_at": timezone.now(),
    }
    rows = list(plan.harvest_entries.values_list("quantity_quintal",
                                                 "sold_price_per_quintal"))
    if not rows:
        return result
    actual = _q(sum((r[0] for r in rows), Decimal("0")), Q3)
    result["actual_total_q"] = actual
    result["variance_q"] = _q(actual - expected, Q3)
    if expected and expected > 0:
        result["variance_percent"] = _q((actual - expected) / expected * 100, Q1)
        result["reason"] = ""
    priced = [(q, p) for q, p in rows if p is not None]
    if priced:
        result["revenue_recorded"] = _q(sum(q * p for q, p in priced), Q2)
        if len(priced) < len(rows):
            result["revenue_note"] = ("Revenue counts only the harvest entries that carry "
                                      "a sold price; entries without one are excluded.")
    else:
        result["revenue_reason"] = "No recorded entry carries a sold price, so revenue is null."
    return result


# ------------------------------------------------------------------ risk flags


def _evidence_specs(farmer, farm, plan, today):
    """Every flag that real rows support right now. Nothing here invents anything."""
    specs = []

    # 1. weather-alert: unread alerts on this farm.
    alerts = (WeatherAlert.objects.filter(farm=farm, is_read=False)
              .order_by("-created_at"))
    for alert in alerts:
        specs.append(dict(
            category=RiskFlag.Category.WEATHER,
            severity=WEATHER_SEVERITY.get(alert.severity, RiskFlag.Severity.INFO),
            title=f"{alert.get_alert_type_display()} risk on {farm.name} ({alert.date_bucket})",
            detail=alert.message,
            source="weather-alert",
            detected_on=alert.date_bucket or alert.created_at.date(),
        ))

    # 2. open-task: overdue calendar tasks for this farm (or farmer-wide with no farm).
    tasks = (FarmTask.objects
             .filter(farmer=farmer)
             .exclude(status=FarmTask.Status.COMPLETED)
             .filter(due_date__lt=today)
             .filter(Q(farm=farm) | Q(farm__isnull=True))
             .order_by("due_date"))
    for task in tasks:
        specs.append(dict(
            category=RiskFlag.Category.OPERATION,
            severity=TASK_PRIORITY_SEVERITY.get(task.priority, RiskFlag.Severity.INFO),
            title=f"Overdue task: {task.title} (due {task.due_date})",
            detail=task.description or f"Due {task.due_date}, priority {task.get_priority_display()}.",
            source="open-task",
            detected_on=today,
        ))

    # 3. irrigation-gap: active schedules past due with no completion since the due date.
    schedules = (IrrigationSchedule.objects
                 .filter(farm=farm, active=True, next_due_date__lt=today)
                 .annotate(done_late=Exists(
                     IrrigationEvent.objects.filter(
                         schedule=OuterRef("pk"), done_date__gte=OuterRef("next_due_date"))))
                 .filter(done_late=False)
                 .order_by("next_due_date"))
    for schedule in schedules:
        days_past = (today - schedule.next_due_date).days
        specs.append(dict(
            category=RiskFlag.Category.IRRIGATION,
            severity=(RiskFlag.Severity.HIGH if days_past >= IRRIGATION_HIGH_AFTER_DAYS
                      else RiskFlag.Severity.WATCH),
            title=f"Irrigation overdue on {farm.name} (due {schedule.next_due_date})",
            detail=f"Active {schedule.get_method_display()} schedule is {days_past} day(s) "
                   f"past due with no irrigation event recorded since the due date.",
            source="irrigation-gap",
            detected_on=today,
        ))

    # 4. field-observation: high-severity observations from the last window.
    observations = (CropObservation.objects
                    .filter(farm=farm, severity=CropObservation.Severity.HIGH,
                            observed_on__gte=today - timedelta(days=OBSERVATION_WINDOW_DAYS))
                    .order_by("-observed_on"))
    for obs in observations:
        specs.append(dict(
            category=OBSERVATION_CATEGORY.get(obs.observation_type, RiskFlag.Category.OPERATION),
            severity=RiskFlag.Severity.HIGH,
            title=f"High-severity {obs.get_observation_type_display()} on {obs.crop} "
                  f"({obs.observed_on})",
            detail=obs.notes or f"Recorded by {obs.recorded_by.username} on the field visit.",
            source="field-observation",
            detected_on=obs.observed_on,
        ))

    # 5. harvest-gap: a harvested crop on this farm with no recorded harvest entry.
    harvested = Crop.objects.filter(farm=farm, status=Crop.Status.HARVESTED).order_by(
        "-harvested_date", "-created_at")
    for crop in harvested:
        date_label = crop.harvested_date or "date not recorded"
        if plan is not None:
            if crop.crop_name.lower() == plan.crop_name.lower() \
                    and not plan.harvest_entries.exists():
                specs.append(dict(
                    category=RiskFlag.Category.OPERATION,
                    severity=RiskFlag.Severity.WATCH,
                    title=f"Harvested {crop.crop_name} at {farm.name} ({date_label}) has "
                          f"no harvest entry on plan '{plan.crop_name}'",
                    detail="The crop row is marked harvested but nothing was recorded "
                           "against this season plan, so plan-vs-actual variance stays null.",
                    source="harvest-gap",
                    detected_on=crop.harvested_date or today,
                ))
        else:
            matching_plan = SeasonPlan.objects.filter(
                farm=farm, crop_name__iexact=crop.crop_name).first()
            if matching_plan is not None and matching_plan.harvest_entries.exists():
                continue
            plan_suffix = (f" on plan '{matching_plan.crop_name}'"
                           if matching_plan is not None else "")
            specs.append(dict(
                category=RiskFlag.Category.OPERATION,
                severity=RiskFlag.Severity.WATCH,
                title=f"Harvested {crop.crop_name} at {farm.name} ({date_label}) has no "
                      f"harvest entry{plan_suffix}",
                detail="A crop on this farm is marked harvested but nothing was recorded "
                       "against it, so plan-vs-actual variance cannot be computed.",
                source="harvest-gap",
                detected_on=crop.harvested_date or today,
            ))
    return specs


def refresh_risk_flags(target, actor):
    """Derive flags from real evidence rows for a SeasonPlan or a Farm, idempotently.

    Returns {"created": int, "updated": int, "flags": [RiskFlag]}. Never changes the
    status of a flag a human already acknowledged or resolved.
    """
    if not getattr(actor, "pk", None):
        raise PermissionDenied("Sign in to refresh risk flags.")
    if isinstance(target, SeasonPlan):
        assert_plan_manageable(actor, target)
        farmer, farm, plan = target.farmer, target.farm, target
    elif isinstance(target, Farm):
        if target.owner_id != actor.pk and not is_platform_admin(actor):
            raise PermissionDenied("This farm belongs to another account.")
        farmer, farm, plan = target.owner, target, None
    else:
        raise ValidationError({"target": "Provide a SeasonPlan or a Farm."})

    today = timezone.localdate()
    created = updated = 0
    with transaction.atomic():
        for spec in _evidence_specs(farmer, farm, plan, today):
            existing = (RiskFlag.objects
                        .filter(source=spec["source"], title=spec["title"],
                                plan_id=plan.pk if plan is not None else None,
                                farm_id=farm.pk)
                        .first())
            if existing is not None:
                changed = False
                for field in ("category", "severity", "detail", "detected_on"):
                    if getattr(existing, field) != spec[field]:
                        setattr(existing, field, spec[field])
                        changed = True
                if changed:
                    existing.save(update_fields=["category", "severity", "detail",
                                                 "detected_on", "updated_at"])
                updated += 1
            else:
                RiskFlag.objects.create(
                    plan=plan, farm=farm,
                    category=spec["category"], severity=spec["severity"],
                    title=spec["title"], detail=spec["detail"], source=spec["source"],
                    detected_on=spec["detected_on"],
                )
                created += 1
    scope = Q(plan=plan) if plan is not None else Q(farm=farm, plan__isnull=True)
    flags = list(RiskFlag.objects.filter(scope).order_by("-detected_on", "-created_at", "pk"))
    return {"created": created, "updated": updated, "flags": flags}


@transaction.atomic
def acknowledge_flag(*, actor, flag_id):
    flag = _lock(RiskFlag, pk=flag_id).select_related("plan", "farm").first()
    if flag is None:
        raise ValidationError({"flag": "No risk flag with that id."})
    if not may_manage_flag(actor, flag):
        raise PermissionDenied("This risk flag belongs to another account.")
    return _risk_transition(flag, RiskFlag.Status.ACKNOWLEDGED, note="")


@transaction.atomic
def resolve_flag(*, actor, flag_id, note=""):
    flag = _lock(RiskFlag, pk=flag_id).select_related("plan", "farm").first()
    if flag is None:
        raise ValidationError({"flag": "No risk flag with that id."})
    if not may_manage_flag(actor, flag):
        raise PermissionDenied("This risk flag belongs to another account.")
    text = (note or "").strip()
    if text and len(text) < 2:
        raise ValidationError({"note": "Write at least two characters if you leave a note."})
    return _risk_transition(flag, RiskFlag.Status.RESOLVED, note=text)


def _risk_transition(flag, target, note=""):
    if target not in RISK_TRANSITIONS[flag.status]:
        raise ValidationError({
            "status": f"Cannot move this risk flag from '{flag.status}' to '{target}'."
        })
    flag.status = target
    if target == RiskFlag.Status.RESOLVED and note:
        flag.resolved_note = note
    flag.save(update_fields=["status", "resolved_note", "updated_at"])
    return flag
