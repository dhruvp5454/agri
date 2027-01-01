"""Planning tests - the honest-number contract, enforced.

Five things every test here is really about:

* the farmer supplies the yield assumption; the projection is arithmetic over inputs and
  records that exist, never a guess (no-history returns a labelled assumed-inputs band
  with confidence `low` and a stated reason; two-history returns a band whose exact low
  and high come from the farmer's own actual/assumed ratios);
* the projection's cost equals the analytics helper's figure for the same ledger rows,
  because it is computed by that helper, not by a second implementation;
* risk flags exist only while evidence rows exist, and refresh is idempotent - the
  second call creates zero new flags;
* variance is null until a real harvest entry is recorded, with a reason;
* Django decides: writes need the Farmer grant (403 `workspace_not_granted`), and
  another tenant's row is always a 404, never a 403 that leaks existence.
"""
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.test import APIClient
from django.test import TestCase

from accounts.models import Role
from accounts.services import grant_role, revoke_role
from analytics.services import ledger_queryset, totals
from calendar_tasks.models import FarmTask
from core.factories import auth_client, make_user
from crops.models import Crop
from farm_finance.models import Transaction
from farms.models import Farm
from field_operations.models import CropObservation
from irrigation.models import IrrigationEvent, IrrigationSchedule
from planning import services
from planning.models import HarvestEntry, RiskFlag, SeasonPlan
from weather.models import WeatherAlert

PLANS = "/api/v1/planning/plans/"
ENTRIES = "/api/v1/planning/harvest-entries/"
FLAGS = "/api/v1/planning/risk-flags/"
OVERVIEW = "/api/v1/planning/overview/"


def make_farmer(username="farmer1"):
    user = make_user(username=username)
    grant_role(user, Role.FARMER)
    return user


def make_farm(owner, name="Green Field"):
    return Farm.objects.create(owner=owner, name=name, location="Test village",
                               area=Decimal("3.000"), area_unit="hectare")


def make_plan(farmer, farm, **overrides):
    defaults = dict(
        farmer=farmer, farm=farm, crop_name="Paddy", season=SeasonPlan.Season.KHARIF,
        area_hectares=Decimal("2.000"), assumed_yield_q_per_ha=Decimal("20.000"),
        sown_date=timezone.localdate() - timedelta(days=60),
        expected_harvest_date=timezone.localdate() + timedelta(days=60),
    )
    defaults.update(overrides)
    return SeasonPlan.objects.create(**defaults)


def make_entry(plan, **overrides):
    defaults = dict(recorded_on=timezone.localdate(), quantity_quintal=Decimal("10.000"))
    defaults.update(overrides)
    return HarvestEntry.objects.create(plan=plan, **defaults)


class ProjectionServiceTests(TestCase):
    """compute_projection: arithmetic over the farmer's own inputs and records only."""

    def setUp(self):
        self.farmer = make_farmer()
        self.farm = make_farm(self.farmer)
        self.plan = make_plan(self.farmer, self.farm)

    def test_expected_total_multiplies_farmer_inputs(self):
        p = services.compute_projection(plan_id=self.plan.pk)
        self.assertEqual(p["expected_total_q"], Decimal("40.000"))

    def test_no_history_returns_assumed_inputs_band_low_confidence(self):
        p = services.compute_projection(plan_id=self.plan.pk)
        self.assertEqual(p["basis"], "assumed-inputs")
        self.assertEqual(p["confidence"], "low")
        self.assertEqual(p["low_q"], Decimal("32.000"))
        self.assertEqual(p["high_q"], Decimal("48.000"))
        self.assertEqual(p["history_count"], 0)

    def test_no_history_states_why_there_is_no_history(self):
        p = services.compute_projection(plan_id=self.plan.pk)
        self.assertIn("No comparable harvest history yet", p["reason"])
        self.assertTrue(any("AgriSathi never guesses a yield" in a for a in p["assumptions"]))

    def test_two_history_records_derive_the_band(self):
        # Two comparable plans of the same crop with actual/assumed ratios 0.8 and 1.5.
        a = make_plan(self.farmer, self.farm, crop_name="paddy",
                      area_hectares=Decimal("2.000"), assumed_yield_q_per_ha=Decimal("25.000"))
        make_entry(a, quantity_quintal=Decimal("40.000"))     # 40/50 = 0.8
        b = make_plan(self.farmer, self.farm, crop_name="PADDY",
                      area_hectares=Decimal("1.000"), assumed_yield_q_per_ha=Decimal("10.000"))
        make_entry(b, quantity_quintal=Decimal("15.000"))     # 15/10 = 1.5
        p = services.compute_projection(plan_id=self.plan.pk)
        self.assertEqual(p["basis"], "harvest-history")
        self.assertEqual(p["confidence"], "medium")
        self.assertEqual(p["low_q"], Decimal("32.000"))   # 40 x 0.8
        self.assertEqual(p["high_q"], Decimal("60.000"))  # 40 x 1.5
        self.assertEqual(p["history_count"], 2)
        self.assertIsNone(p["reason"])

    def test_single_comparable_record_is_still_assumed_inputs(self):
        a = make_plan(self.farmer, self.farm, crop_name="paddy")
        make_entry(a, quantity_quintal=Decimal("18.000"))
        p = services.compute_projection(plan_id=self.plan.pk)
        self.assertEqual(p["basis"], "assumed-inputs")
        self.assertEqual(p["confidence"], "low")
        self.assertIn("Only 1 comparable harvest record", p["reason"])

    def test_four_ratio_plans_earn_high_confidence(self):
        for i in range(4):
            a = make_plan(self.farmer, self.farm, crop_name="paddy",
                          area_hectares=Decimal("1.000"),
                          assumed_yield_q_per_ha=Decimal("10.000"))
            make_entry(a, quantity_quintal=Decimal(str(6 + i)))
        p = services.compute_projection(plan_id=self.plan.pk)
        self.assertEqual(p["basis"], "harvest-history")
        self.assertEqual(p["confidence"], "high")

    def test_other_farmers_history_does_not_set_the_band(self):
        other = make_farmer("otherfarmer")
        other_farm = make_farm(other, "Other Field")
        a = make_plan(other, other_farm, crop_name="Paddy")
        make_entry(a, quantity_quintal=Decimal("500.000"))
        p = services.compute_projection(plan_id=self.plan.pk)
        self.assertEqual(p["basis"], "assumed-inputs")

    def test_different_crop_history_does_not_set_the_band(self):
        a = make_plan(self.farmer, self.farm, crop_name="Maize")
        make_entry(a)
        make_entry(a, quantity_quintal=Decimal("9.000"))
        p = services.compute_projection(plan_id=self.plan.pk)
        self.assertEqual(p["basis"], "assumed-inputs")

    def test_projection_persists_snapshot_on_the_plan(self):
        services.compute_projection(plan_id=self.plan.pk)
        self.plan.refresh_from_db()
        self.assertIsNotNone(self.plan.computed_at)
        self.assertEqual(self.plan.projected_total_q, Decimal("40.000"))
        self.assertEqual(self.plan.basis, SeasonPlan.Basis.ASSUMED_INPUTS)
        self.assertEqual(self.plan.confidence, SeasonPlan.Confidence.LOW)
        self.assertIsInstance(self.plan.assumptions, list)
        self.assertTrue(self.plan.assumptions)

    def test_cost_equals_analytics_figure_for_same_rows(self):
        Transaction.objects.create(farmer=self.farmer, farm=self.farm, type="expense",
                                   category="seed", amount=Decimal("100.50"),
                                   date=self.plan.sown_date + timedelta(days=1))
        Transaction.objects.create(farmer=self.farmer, farm=self.farm, type="expense",
                                   category="labor", amount=Decimal("49.50"),
                                   date=self.plan.sown_date + timedelta(days=2))
        Transaction.objects.create(farmer=self.farmer, farm=self.farm, type="income",
                                   category="crop_sale", amount=Decimal("999.00"),
                                   date=self.plan.sown_date + timedelta(days=2))
        # A row outside the plan window must not leak into the cost.
        before = self.plan.sown_date - timedelta(days=5)
        Transaction.objects.create(farmer=self.farmer, farm=self.farm, type="expense",
                                   category="rent", amount=Decimal("700.00"), date=before)
        qs = ledger_queryset(Transaction, self.farmer, date_from=self.plan.sown_date,
                             date_to=self.plan.expected_harvest_date, farm=self.farm.pk)
        expected_cost = totals(qs)["expense"]
        p = services.compute_projection(plan_id=self.plan.pk)
        self.assertEqual(p["cost"], Decimal("150.00"))
        self.assertEqual(p["cost"], expected_cost)

    def test_cost_null_with_reason_when_plan_has_no_date_window(self):
        plan = make_plan(self.farmer, self.farm, crop_name="Onion",
                         sown_date=None, expected_harvest_date=None)
        p = services.compute_projection(plan_id=plan.pk)
        self.assertIsNone(p["cost"])
        self.assertIn("no window", p["cost_reason"])

    def test_revenue_and_margin_null_without_price(self):
        p = services.compute_projection(plan_id=self.plan.pk)
        self.assertIsNone(p["revenue_expected"])
        self.assertIsNone(p["margin_expected"])
        self.assertIn("expected price", p["revenue_reason"])

    def test_revenue_and_margin_when_price_entered(self):
        Transaction.objects.create(farmer=self.farmer, farm=self.farm, type="expense",
                                   category="seed", amount=Decimal("500.00"),
                                   date=self.plan.sown_date)
        plan = make_plan(self.farmer, self.farm, crop_name="Tomato",
                         expected_price_per_quintal=Decimal("30.00"))
        p = services.compute_projection(plan_id=plan.pk)
        self.assertEqual(p["revenue_expected"], Decimal("1200.00"))
        self.assertEqual(p["margin_expected"], Decimal("700.00"))

    def test_compute_by_actor_enforces_ownership(self):
        stranger = make_farmer("stranger")
        with self.assertRaises(PermissionDenied):
            services.compute_projection(plan_id=self.plan.pk, actor=stranger)

    def test_compute_missing_plan_raises(self):
        with self.assertRaises(ValidationError):
            services.compute_projection(plan_id=99999)

    def test_projection_payload_is_none_before_first_compute(self):
        self.assertIsNone(services.projection_payload(self.plan))


class CompareServiceTests(TestCase):

    def setUp(self):
        self.farmer = make_farmer()
        self.farm = make_farm(self.farmer)
        self.plan = make_plan(self.farmer, self.farm)

    def test_variance_null_without_harvest_entries(self):
        result = services.compare_plan_vs_actual(self.plan)
        self.assertIsNone(result["variance_q"])
        self.assertIsNone(result["variance_percent"])
        self.assertIn("variance stays null", result["reason"])

    def test_closed_plan_without_entries_returns_null_variance(self):
        services.activate_plan(actor=self.farmer, plan_id=self.plan.pk)
        services.close_plan(actor=self.farmer, plan_id=self.plan.pk)
        self.plan.refresh_from_db()
        result = services.compare_plan_vs_actual(self.plan)
        self.assertEqual(self.plan.status, SeasonPlan.Status.CLOSED)
        self.assertIsNone(result["actual_total_q"])
        self.assertIsNone(result["variance_q"])

    def test_variance_computed_from_real_entries(self):
        make_entry(self.plan, quantity_quintal=Decimal("24.000"))
        make_entry(self.plan, quantity_quintal=Decimal("20.000"))
        result = services.compare_plan_vs_actual(self.plan)
        self.assertEqual(result["actual_total_q"], Decimal("44.000"))
        self.assertEqual(result["variance_q"], Decimal("4.000"))
        self.assertEqual(result["variance_percent"], Decimal("10.0"))

    def test_revenue_recorded_only_counts_priced_entries(self):
        make_entry(self.plan, quantity_quintal=Decimal("10.000"),
                   sold_price_per_quintal=Decimal("25.00"))
        make_entry(self.plan, quantity_quintal=Decimal("5.000"))
        result = services.compare_plan_vs_actual(self.plan)
        self.assertEqual(result["revenue_recorded"], Decimal("250.00"))
        self.assertIn("entries without one are excluded", result["revenue_note"])

    def test_revenue_reason_when_nothing_priced(self):
        make_entry(self.plan, quantity_quintal=Decimal("10.000"))
        result = services.compare_plan_vs_actual(self.plan)
        self.assertIsNone(result["revenue_recorded"])
        self.assertIn("sold price", result["revenue_reason"])


class RiskFlagRefreshTests(TestCase):
    """refresh_risk_flags derives from real rows only, and is idempotent."""

    def setUp(self):
        self.farmer = make_farmer()
        self.farm = make_farm(self.farmer)
        self.plan = make_plan(self.farmer, self.farm)
        self.today = timezone.localdate()

    def test_no_evidence_returns_empty_list_and_creates_nothing(self):
        result = services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(result["created"], 0)
        self.assertEqual(result["flags"], [])
        self.assertEqual(RiskFlag.objects.count(), 0)

    def test_unread_weather_alert_creates_flag(self):
        WeatherAlert.objects.create(farmer=self.farmer, farm=self.farm,
                                    alert_type=WeatherAlert.AlertType.HEAVY_RAIN,
                                    severity=WeatherAlert.Severity.HIGH,
                                    message="Very heavy rain expected.",
                                    date_bucket=self.today)
        result = services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(result["created"], 1)
        flag = result["flags"][0]
        self.assertEqual(flag.source, "weather-alert")
        self.assertEqual(flag.category, "weather")
        self.assertEqual(flag.severity, "high")
        self.assertEqual(flag.plan, self.plan)

    def test_read_alerts_produce_no_flag(self):
        WeatherAlert.objects.create(farmer=self.farmer, farm=self.farm,
                                    alert_type=WeatherAlert.AlertType.HEAT,
                                    severity=WeatherAlert.Severity.MEDIUM,
                                    message="Hot.", date_bucket=self.today, is_read=True)
        result = services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(result["created"], 0)

    def test_overdue_task_creates_flag(self):
        FarmTask.objects.create(farmer=self.farmer, farm=self.farm, title="Spray neem oil",
                                due_date=self.today - timedelta(days=2),
                                priority=FarmTask.Priority.HIGH)
        result = services.refresh_risk_flags(self.plan, self.farmer)
        sources = [f.source for f in result["flags"]]
        self.assertIn("open-task", sources)
        flag = RiskFlag.objects.get(source="open-task")
        self.assertEqual(flag.severity, "high")

    def test_completed_and_future_tasks_produce_no_flag(self):
        FarmTask.objects.create(farmer=self.farmer, farm=self.farm, title="Done thing",
                                due_date=self.today - timedelta(days=5),
                                status=FarmTask.Status.COMPLETED)
        FarmTask.objects.create(farmer=self.farmer, farm=self.farm, title="Future thing",
                                due_date=self.today + timedelta(days=5))
        result = services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(result["created"], 0)

    def test_other_farm_task_does_not_flag_this_plan(self):
        other_farm = make_farm(self.farmer, "Hill Plot")
        FarmTask.objects.create(farmer=self.farmer, farm=other_farm, title="Other farm task",
                                due_date=self.today - timedelta(days=1))
        result = services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(result["created"], 0)

    def test_farmerwide_task_without_farm_flags_every_plan_farm(self):
        FarmTask.objects.create(farmer=self.farmer, farm=None, title="Buy fertilizer",
                                due_date=self.today - timedelta(days=1))
        result = services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(result["created"], 1)

    def test_irrigation_gap_high_when_days_past_threshold(self):
        sched = IrrigationSchedule.objects.create(
            farmer=self.farmer, farm=self.farm, method="canal", frequency_days=3,
            next_due_date=self.today - timedelta(days=5))
        result = services.refresh_risk_flags(self.plan, self.farmer)
        flag = RiskFlag.objects.get(source="irrigation-gap")
        self.assertEqual(flag.severity, "high")
        self.assertEqual(flag.category, "irrigation")
        self.assertIn("5 day(s) past due", flag.detail)
        self.assertEqual(sched.events.count(), 0)

    def test_irrigation_gap_watch_when_recently_overdue(self):
        IrrigationSchedule.objects.create(
            farmer=self.farmer, farm=self.farm, method="drip", frequency_days=3,
            next_due_date=self.today - timedelta(days=1))
        RiskFlag.objects.all().delete()
        services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(RiskFlag.objects.get(source="irrigation-gap").severity, "watch")

    def test_irrigation_completed_since_due_produces_no_gap(self):
        sched = IrrigationSchedule.objects.create(
            farmer=self.farmer, farm=self.farm, method="canal", frequency_days=3,
            next_due_date=self.today - timedelta(days=4))
        IrrigationEvent.objects.create(schedule=sched, done_date=self.today - timedelta(days=3))
        services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(RiskFlag.objects.filter(source="irrigation-gap").count(), 0)

    def test_inactive_schedule_produces_no_gap(self):
        IrrigationSchedule.objects.create(
            farmer=self.farmer, farm=self.farm, method="canal", frequency_days=3,
            next_due_date=self.today - timedelta(days=9), active=False)
        services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(RiskFlag.objects.count(), 0)

    def test_high_severity_observation_creates_flag(self):
        CropObservation.objects.create(farm=self.farm, recorded_by=self.farmer,
                                       crop="Paddy", observation_type="pest",
                                       severity="high", notes="Stem borer found.",
                                       observed_on=self.today - timedelta(days=2))
        services.refresh_risk_flags(self.plan, self.farmer)
        flag = RiskFlag.objects.get(source="field-observation")
        self.assertEqual(flag.severity, "high")
        self.assertEqual(flag.category, "pest")

    def test_low_severity_or_old_observation_produce_no_flag(self):
        CropObservation.objects.create(farm=self.farm, recorded_by=self.farmer,
                                       crop="Paddy", observation_type="pest",
                                       severity="low", observed_on=self.today)
        CropObservation.objects.create(farm=self.farm, recorded_by=self.farmer,
                                       crop="Paddy", observation_type="disease",
                                       severity="high",
                                       observed_on=self.today
                                                   - timedelta(days=services.OBSERVATION_WINDOW_DAYS + 10))
        services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(RiskFlag.objects.filter(source="field-observation").count(), 0)

    def test_harvest_gap_when_crop_harvested_without_entry(self):
        Crop.objects.create(farm=self.farm, crop_name="Paddy",
                            status=Crop.Status.HARVESTED,
                            harvested_date=self.today - timedelta(days=1))
        services.refresh_risk_flags(self.plan, self.farmer)
        flag = RiskFlag.objects.get(source="harvest-gap")
        self.assertEqual(flag.plan, self.plan)
        self.assertIn("no harvest entry", flag.title)

    def test_no_harvest_gap_once_entry_recorded(self):
        Crop.objects.create(farm=self.farm, crop_name="Paddy",
                            status=Crop.Status.HARVESTED,
                            harvested_date=self.today - timedelta(days=1))
        make_entry(self.plan)
        services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(RiskFlag.objects.filter(source="harvest-gap").count(), 0)

    def test_second_refresh_creates_zero_new_flags(self):
        WeatherAlert.objects.create(farmer=self.farmer, farm=self.farm,
                                    alert_type=WeatherAlert.AlertType.WIND,
                                    severity=WeatherAlert.Severity.LOW,
                                    message="Windy.", date_bucket=self.today)
        FarmTask.objects.create(farmer=self.farmer, farm=self.farm, title="Weed the plot",
                                due_date=self.today - timedelta(days=3))
        first = services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(first["created"], 2)
        second = services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(second["created"], 0)
        self.assertEqual(second["updated"], 2)
        self.assertEqual(RiskFlag.objects.count(), 2)
        third = services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(third["created"], 0)
        self.assertEqual(RiskFlag.objects.count(), 2)

    def test_refresh_never_reopens_acknowledged_flag(self):
        alert = WeatherAlert.objects.create(farmer=self.farmer, farm=self.farm,
                                            alert_type=WeatherAlert.AlertType.FROST,
                                            severity=WeatherAlert.Severity.HIGH,
                                            message="Frost.", date_bucket=self.today)
        services.refresh_risk_flags(self.plan, self.farmer)
        flag = RiskFlag.objects.get(source="weather-alert")
        services.acknowledge_flag(actor=self.farmer, flag_id=flag.pk)
        alert.message = "Frost, worse than we thought."
        alert.save()
        result = services.refresh_risk_flags(self.plan, self.farmer)
        self.assertEqual(result["created"], 0)
        flag.refresh_from_db()
        self.assertEqual(flag.status, RiskFlag.Status.ACKNOWLEDGED)
        self.assertEqual(flag.detail, "Frost, worse than we thought.")

    def test_farm_scoped_refresh_creates_planless_flags(self):
        WeatherAlert.objects.create(farmer=self.farmer, farm=self.farm,
                                    alert_type=WeatherAlert.AlertType.HEAT,
                                    severity=WeatherAlert.Severity.MEDIUM,
                                    message="Heat.", date_bucket=self.today)
        result = services.refresh_risk_flags(self.farm, self.farmer)
        flag = result["flags"][0]
        self.assertIsNone(flag.plan_id)
        self.assertEqual(flag.farm, self.farm)
        self.assertEqual(result["created"], 1)

    def test_farm_scoped_harvest_gap_for_unplanned_harvested_crop(self):
        Crop.objects.create(farm=self.farm, crop_name="Sesame",
                            status=Crop.Status.HARVESTED, harvested_date=self.today)
        result = services.refresh_risk_flags(self.farm, self.farmer)
        flag = RiskFlag.objects.get(source="harvest-gap")
        self.assertIn("no harvest entry", flag.title)
        self.assertIsNone(flag.plan_id)

    def test_refresh_rejects_other_farmers_plan(self):
        stranger = make_farmer("stranger")
        with self.assertRaises(PermissionDenied):
            services.refresh_risk_flags(self.plan, stranger)

    def test_refresh_rejects_other_farmers_farm(self):
        stranger = make_farmer("stranger")
        with self.assertRaises(PermissionDenied):
            services.refresh_risk_flags(self.farm, stranger)

    def test_refresh_rejects_nonsense_target(self):
        with self.assertRaises(ValidationError):
            services.refresh_risk_flags("not-a-target", self.farmer)

    def test_refresh_requires_signed_in_actor(self):
        from django.contrib.auth.models import AnonymousUser
        with self.assertRaises(PermissionDenied):
            services.refresh_risk_flags(self.plan, AnonymousUser())


class PlanTransitionServiceTests(TestCase):

    def setUp(self):
        self.farmer = make_farmer()
        self.farm = make_farm(self.farmer)
        self.plan = make_plan(self.farmer, self.farm)

    def test_draft_to_active(self):
        plan = services.activate_plan(actor=self.farmer, plan_id=self.plan.pk)
        self.assertEqual(plan.status, SeasonPlan.Status.ACTIVE)

    def test_active_to_closed(self):
        services.activate_plan(actor=self.farmer, plan_id=self.plan.pk)
        plan = services.close_plan(actor=self.farmer, plan_id=self.plan.pk)
        self.assertEqual(plan.status, SeasonPlan.Status.CLOSED)

    def test_draft_to_closed_is_illegal(self):
        with self.assertRaises(ValidationError):
            services.close_plan(actor=self.farmer, plan_id=self.plan.pk)

    def test_closed_is_terminal(self):
        services.activate_plan(actor=self.farmer, plan_id=self.plan.pk)
        services.close_plan(actor=self.farmer, plan_id=self.plan.pk)
        with self.assertRaises(ValidationError):
            services.activate_plan(actor=self.farmer, plan_id=self.plan.pk)

    def test_update_on_closed_plan_refused(self):
        services.activate_plan(actor=self.farmer, plan_id=self.plan.pk)
        services.close_plan(actor=self.farmer, plan_id=self.plan.pk)
        with self.assertRaises(ValidationError):
            services.update_plan(actor=self.farmer, plan_id=self.plan.pk,
                                 data={"area_hectares": Decimal("5.000")})

    def test_other_farmer_cannot_update(self):
        stranger = make_farmer("stranger")
        with self.assertRaises(PermissionDenied):
            services.update_plan(actor=stranger, plan_id=self.plan.pk,
                                 data={"area_hectares": Decimal("5.000")})

    def test_delete_cascades_entries_and_flags(self):
        services.refresh_risk_flags(self.plan, self.farmer)
        FarmTask.objects.create(farmer=self.farmer, farm=self.farm, title="Late task",
                                due_date=timezone.localdate() - timedelta(days=1))
        services.refresh_risk_flags(self.plan, self.farmer)
        make_entry(self.plan)
        self.assertEqual(self.plan.risk_flags.count(), 1)
        services.delete_plan(actor=self.farmer, plan_id=self.plan.pk)
        self.assertEqual(HarvestEntry.objects.count(), 0)
        self.assertEqual(RiskFlag.objects.count(), 0)

    def test_create_plan_requires_own_farm(self):
        stranger = make_farmer("stranger")
        with self.assertRaises(PermissionDenied):
            services.create_plan(actor=stranger, data={
                "farm": self.farm, "crop_name": "Paddy",
                "area_hectares": Decimal("1.000"),
                "assumed_yield_q_per_ha": Decimal("10.000"),
            })

    def test_create_plan_for_actor_stores_farmer_and_draft(self):
        plan = services.create_plan(actor=self.farmer, data={
            "farm": self.farm, "crop_name": "Maize",
            "area_hectares": Decimal("1.500"),
            "assumed_yield_q_per_ha": Decimal("30.000"),
        })
        self.assertEqual(plan.farmer, self.farmer)
        self.assertEqual(plan.status, SeasonPlan.Status.DRAFT)


class RiskFlagTransitionTests(TestCase):

    def setUp(self):
        self.farmer = make_farmer()
        self.farm = make_farm(self.farmer)
        self.plan = make_plan(self.farmer, self.farm)
        FarmTask.objects.create(farmer=self.farmer, farm=self.farm, title="Late task",
                                due_date=timezone.localdate() - timedelta(days=1))
        services.refresh_risk_flags(self.plan, self.farmer)
        self.flag = RiskFlag.objects.get()

    def test_open_to_acknowledged(self):
        flag = services.acknowledge_flag(actor=self.farmer, flag_id=self.flag.pk)
        self.assertEqual(flag.status, RiskFlag.Status.ACKNOWLEDGED)

    def test_open_to_resolved_with_note(self):
        flag = services.resolve_flag(actor=self.farmer, flag_id=self.flag.pk,
                                     note="Task completed yesterday.")
        self.assertEqual(flag.status, RiskFlag.Status.RESOLVED)
        self.assertEqual(flag.resolved_note, "Task completed yesterday.")

    def test_acknowledged_to_resolved(self):
        services.acknowledge_flag(actor=self.farmer, flag_id=self.flag.pk)
        flag = services.resolve_flag(actor=self.farmer, flag_id=self.flag.pk)
        self.assertEqual(flag.status, RiskFlag.Status.RESOLVED)

    def test_resolved_cannot_be_acknowledged(self):
        services.resolve_flag(actor=self.farmer, flag_id=self.flag.pk)
        with self.assertRaises(ValidationError):
            services.acknowledge_flag(actor=self.farmer, flag_id=self.flag.pk)

    def test_one_character_note_is_refused(self):
        with self.assertRaises(ValidationError):
            services.resolve_flag(actor=self.farmer, flag_id=self.flag.pk, note="x")

    def test_other_farmer_cannot_acknowledge(self):
        stranger = make_farmer("stranger")
        with self.assertRaises(PermissionDenied):
            services.acknowledge_flag(actor=stranger, flag_id=self.flag.pk)


class PlanApiTests(TestCase):
    """Workspace enforcement, ownership, cross-tenant 404s and the actions."""

    def setUp(self):
        self.farmer = make_farmer()
        self.farm = make_farm(self.farmer)
        self.client = auth_client(self.farmer)
        self.other = make_farmer("otherfarmer")
        self.other_farm = make_farm(self.other, "Their Field")
        self.other_plan = make_plan(self.other, self.other_farm)

    def _plan_payload(self, **overrides):
        payload = {
            "farm": self.farm.pk, "crop_name": "Paddy", "season": "kharif",
            "area_hectares": "2.000", "assumed_yield_q_per_ha": "20.000",
            "sown_date": str(timezone.localdate() - timedelta(days=30)),
            "expected_harvest_date": str(timezone.localdate() + timedelta(days=60)),
            "expected_price_per_quintal": "30.00",
        }
        payload.update(overrides)
        return payload

    def _create_plan(self, **overrides):
        res = self.client.post(PLANS, self._plan_payload(**overrides), format="json")
        self.assertEqual(res.status_code, 201, res.data)
        return res.data

    # ---- auth / workspace ----------------------------------------------------

    def test_list_requires_authentication(self):
        res = APIClient().get(PLANS)
        self.assertEqual(res.status_code, 401)

    def test_write_without_farmer_grant_is_403_workspace_not_granted(self):
        # Every new account holds an approved Farmer grant by default (accounts signal),
        # so a real "outside the Farmer workspace" test must revoke it first.
        buyer = make_user("buyer1")
        revoke_role(buyer, Role.FARMER)
        grant_role(buyer, Role.BUYER)
        client = auth_client(buyer)
        res = client.post(PLANS, {"farm": 1, "crop_name": "Paddy", "area_hectares": "1",
                                  "assumed_yield_q_per_ha": "10"}, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        self.assertEqual(res.data["error"]["code"], "workspace_not_granted")

    def test_unapproved_farmer_grant_cannot_write(self):
        user = make_user("unverified")
        grant_role(user, Role.FARMER, is_approved=False)
        client = auth_client(user)
        res = client.post(PLANS, self._plan_payload(), format="json")
        self.assertEqual(res.status_code, 403, res.data)
        self.assertEqual(res.data["error"]["code"], "workspace_not_granted")

    def test_cross_tenant_plan_read_is_404(self):
        res = self.client.get(f"{PLANS}{self.other_plan.pk}/")
        self.assertEqual(res.status_code, 404)

    def test_cross_tenant_plan_delete_is_404(self):
        res = self.client.delete(f"{PLANS}{self.other_plan.pk}/")
        self.assertEqual(res.status_code, 404)

    def test_cross_tenant_compute_is_404(self):
        res = self.client.post(f"{PLANS}{self.other_plan.pk}/compute/", {}, format="json")
        self.assertEqual(res.status_code, 404)

    # ---- creation and validation ----------------------------------------------

    def test_create_plan_defaults_to_draft_and_is_manageable(self):
        data = self._create_plan()
        self.assertEqual(data["status"], "draft")
        self.assertEqual(data["status_display"], "Draft")
        self.assertEqual(data["season_display"], "Kharif")
        self.assertTrue(data["can_manage"])
        self.assertIsNone(data["projection"])

    def test_assumed_yield_is_required_input(self):
        payload = self._plan_payload()
        del payload["assumed_yield_q_per_ha"]
        res = self.client.post(PLANS, payload, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("assumed_yield_q_per_ha", res.data["error"]["errors"])

    def test_zero_area_is_refused(self):
        res = self.client.post(PLANS, self._plan_payload(area_hectares="0.000"),
                               format="json")
        self.assertEqual(res.status_code, 400)

    def test_other_farm_is_refused_on_create(self):
        res = self.client.post(PLANS, self._plan_payload(farm=self.other_farm.pk),
                               format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("farm", res.data["error"]["errors"])

    def test_bad_season_is_refused(self):
        res = self.client.post(PLANS, self._plan_payload(season="monsoon"), format="json")
        self.assertEqual(res.status_code, 400)

    def test_harvest_before_sown_is_refused(self):
        res = self.client.post(
            PLANS, self._plan_payload(sown_date="2026-06-01",
                                      expected_harvest_date="2026-01-01"),
            format="json")
        self.assertEqual(res.status_code, 400)

    # ---- updates ---------------------------------------------------------------

    def test_update_plan_fields(self):
        data = self._create_plan()
        res = self.client.patch(f"{PLANS}{data['id']}/", {"area_hectares": "3.000"},
                                format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["area_hectares"], "3.000")

    def test_status_is_not_writable_through_the_serialiser(self):
        data = self._create_plan()
        res = self.client.patch(f"{PLANS}{data['id']}/", {"status": "closed"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], "draft")

    def test_closed_plan_rejects_further_edits(self):
        data = self._create_plan()
        self.client.post(f"{PLANS}{data['id']}/activate/", {}, format="json")
        self.client.post(f"{PLANS}{data['id']}/close/", {}, format="json")
        res = self.client.patch(f"{PLANS}{data['id']}/", {"area_hectares": "1.000"},
                                format="json")
        self.assertEqual(res.status_code, 400)

    def test_activate_then_close_transition_via_api(self):
        data = self._create_plan()
        res = self.client.post(f"{PLANS}{data['id']}/activate/", {}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["status"], "active")
        res = self.client.post(f"{PLANS}{data['id']}/close/", {}, format="json")
        self.assertEqual(res.data["status"], "closed")
        self.assertFalse(res.data["can_manage"])

    def test_illegal_direct_close_from_draft_is_400(self):
        data = self._create_plan()
        res = self.client.post(f"{PLANS}{data['id']}/close/", {}, format="json")
        self.assertEqual(res.status_code, 400)

    # ---- compute / compare / refresh -------------------------------------------

    def test_compute_endpoint_returns_projection_and_persists_it(self):
        data = self._create_plan()
        res = self.client.post(f"{PLANS}{data['id']}/compute/", {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        projection = res.data["projection"]
        self.assertEqual(Decimal(projection["expected_total_q"]), Decimal("40.000"))
        self.assertEqual(projection["basis"], "assumed-inputs")
        self.assertEqual(projection["confidence"], "low")
        self.assertTrue(projection["assumptions"])
        self.assertIsNotNone(projection["computed_at"])
        self.assertIsNotNone(res.data["plan"]["computed_at"])
        self.assertEqual(res.data["plan"]["projected_low_q"], "32.000")

    def test_compare_endpoint_null_variance_until_entry_exists(self):
        data = self._create_plan()
        res = self.client.get(f"{PLANS}{data['id']}/compare/")
        self.assertEqual(res.status_code, 200)
        self.assertIsNone(res.data["variance_q"])
        self.assertIn("reason", res.data)

    def test_refresh_risks_endpoint_is_idempotent(self):
        FarmTask.objects.create(farmer=self.farmer, farm=self.farm, title="Late task",
                                due_date=timezone.localdate() - timedelta(days=1))
        data = self._create_plan()
        url = f"{PLANS}{data['id']}/refresh-risks/"
        first = self.client.post(url, {}, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(first.data["created"], 1)
        self.assertEqual(len(first.data["flags"]), 1)
        second = self.client.post(url, {}, format="json")
        self.assertEqual(second.data["created"], 0)
        self.assertEqual(RiskFlag.objects.count(), 1)

    def test_refresh_risks_on_clean_plan_creates_nothing(self):
        data = self._create_plan()
        res = self.client.post(f"{PLANS}{data['id']}/refresh-risks/", {}, format="json")
        self.assertEqual(res.data["created"], 0)
        self.assertEqual(res.data["flags"], [])

    # ---- filters and listing ----------------------------------------------------

    def test_list_is_scoped_to_own_plans_and_paginates(self):
        self._create_plan()
        res = self.client.get(PLANS)
        self.assertEqual(res.status_code, 200)
        self.assertIn("results", res.data)
        self.assertEqual(res.data["count"], 1)

    def test_status_and_farm_filters(self):
        self._create_plan()
        self._create_plan(crop_name="Maize")
        res = self.client.get(PLANS, {"status": "draft"})
        self.assertEqual(res.data["count"], 2)
        res = self.client.get(PLANS, {"status": "active"})
        self.assertEqual(res.data["count"], 0)
        res = self.client.get(PLANS, {"farm": self.farm.pk})
        self.assertEqual(res.data["count"], 2)
        res = self.client.get(PLANS, {"farm": self.other_farm.pk})
        self.assertEqual(res.data["count"], 0)

    def test_admin_can_read_all_plans(self):
        admin = make_user("admin1")
        grant_role(admin, Role.ADMIN)
        data = self._create_plan()
        client = auth_client(admin)
        res = client.get(PLANS)
        ids = [row["id"] for row in res.data["results"]]
        self.assertIn(data["id"], ids)
        self.assertIn(self.other_plan.pk, ids)

    def test_serializer_exposes_projection_band_and_confidence_fields(self):
        data = self._create_plan()
        self.client.post(f"{PLANS}{data['id']}/compute/", {}, format="json")
        res = self.client.get(f"{PLANS}{data['id']}/")
        for key in ("projection", "basis", "basis_display", "confidence",
                    "confidence_display", "assumptions", "computed_at", "history_count",
                    "harvest_entry_count", "open_risk_count", "variance_q"):
            self.assertIn(key, res.data)


class HarvestEntryApiTests(TestCase):

    def setUp(self):
        self.farmer = make_farmer()
        self.farm = make_farm(self.farmer)
        self.client = auth_client(self.farmer)
        self.plan = make_plan(self.farmer, self.farm)
        self.other = make_farmer("otherfarmer")
        self.other_plan = make_plan(self.other, make_farm(self.other, "Their Field"))

    def _create_entry(self, **overrides):
        payload = {"plan": self.plan.pk, "recorded_on": str(timezone.localdate()),
                   "quantity_quintal": "12.500", "sold_price_per_quintal": "22.00",
                   "buyer_name": "Local mandi"}
        payload.update(overrides)
        res = self.client.post(ENTRIES, payload, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        return res.data

    def test_create_entry_and_it_shows_in_plan_variance(self):
        self._create_entry()
        res = self.client.get(f"{PLANS}{self.plan.pk}/compare/")
        self.assertEqual(Decimal(res.data["actual_total_q"]), Decimal("12.500"))
        self.assertIsNotNone(res.data["variance_q"])

    def test_entry_on_otherfarmers_plan_is_rejected(self):
        res = self.client.post(ENTRIES, {"plan": self.other_plan.pk,
                                         "quantity_quintal": "5.0"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_quantity_must_be_positive(self):
        res = self.client.post(ENTRIES, {"plan": self.plan.pk, "quantity_quintal": "0"},
                               format="json")
        self.assertEqual(res.status_code, 400)

    def test_moisture_over_hundred_is_refused(self):
        res = self.client.post(ENTRIES, {"plan": self.plan.pk, "quantity_quintal": "5",
                                         "moisture_percent": "150"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_cross_tenant_entry_read_is_404(self):
        entry = self._create_entry()
        other_client = auth_client(self.other)
        res = other_client.get(f"{ENTRIES}{entry['id']}/")
        self.assertEqual(res.status_code, 404)

    def test_entry_update_and_delete(self):
        entry = self._create_entry()
        res = self.client.patch(f"{ENTRIES}{entry['id']}/", {"quantity_quintal": "13.000"},
                                format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["quantity_quintal"], "13.000")
        res = self.client.delete(f"{ENTRIES}{entry['id']}/")
        self.assertEqual(res.status_code, 204)
        self.assertEqual(HarvestEntry.objects.count(), 0)

    def test_entry_list_filter_by_plan(self):
        self._create_entry()
        res = self.client.get(ENTRIES, {"plan": self.plan.pk})
        self.assertEqual(res.data["count"], 1)

    def test_write_without_farmer_workspace_is_refused(self):
        buyer = make_user("buyer2")
        revoke_role(buyer, Role.FARMER)
        grant_role(buyer, Role.BUYER)
        client = auth_client(buyer)
        res = client.post(ENTRIES, {"plan": 1, "quantity_quintal": "1"}, format="json")
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.data["error"]["code"], "workspace_not_granted")

    def test_new_entry_on_closed_plan_is_refused(self):
        services.activate_plan(actor=self.farmer, plan_id=self.plan.pk)
        services.close_plan(actor=self.farmer, plan_id=self.plan.pk)
        res = self.client.post(ENTRIES, {"plan": self.plan.pk, "quantity_quintal": "5"},
                               format="json")
        self.assertEqual(res.status_code, 400)


class RiskFlagApiTests(TestCase):

    def setUp(self):
        self.farmer = make_farmer()
        self.farm = make_farm(self.farmer)
        self.client = auth_client(self.farmer)
        self.plan = make_plan(self.farmer, self.farm)
        FarmTask.objects.create(farmer=self.farmer, farm=self.farm, title="Late task",
                                due_date=timezone.localdate() - timedelta(days=1))
        services.refresh_risk_flags(self.plan, self.farmer)
        self.flag = RiskFlag.objects.get()
        self.other = make_farmer("otherfarmer")

    def test_list_only_own_flags(self):
        res = self.client.get(FLAGS)
        self.assertEqual(res.data["count"], 1)
        other_client = auth_client(self.other)
        res = other_client.get(FLAGS)
        self.assertEqual(res.data["count"], 0)

    def test_cross_tenant_flag_is_404(self):
        other_client = auth_client(self.other)
        res = other_client.post(f"{FLAGS}{self.flag.pk}/acknowledge/", {}, format="json")
        self.assertEqual(res.status_code, 404)

    def test_acknowledge_endpoint(self):
        res = self.client.post(f"{FLAGS}{self.flag.pk}/acknowledge/", {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], "acknowledged")
        self.assertEqual(res.data["status_display"], "Acknowledged")
        self.assertTrue(res.data["can_manage"])

    def test_resolve_endpoint_stores_note(self):
        res = self.client.post(f"{FLAGS}{self.flag.pk}/resolve/",
                               {"note": "Task finished after all."}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], "resolved")
        self.assertEqual(res.data["resolved_note"], "Task finished after all.")

    def test_acknowledging_a_resolved_flag_is_400(self):
        self.client.post(f"{FLAGS}{self.flag.pk}/resolve/", {}, format="json")
        res = self.client.post(f"{FLAGS}{self.flag.pk}/acknowledge/", {}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_flags_are_not_directly_writable(self):
        res = self.client.post(FLAGS, {"title": "Made up risk"}, format="json")
        self.assertEqual(res.status_code, 405)
        res = self.client.patch(f"{FLAGS}{self.flag.pk}/", {"severity": "info"},
                                format="json")
        self.assertEqual(res.status_code, 405)

    def test_flag_filter_by_plan_and_status(self):
        res = self.client.get(FLAGS, {"plan": self.plan.pk, "status": "open"})
        self.assertEqual(res.data["count"], 1)
        res = self.client.get(FLAGS, {"status": "resolved"})
        self.assertEqual(res.data["count"], 0)

    def test_flag_serializer_surfaces_source_and_evidence_fields(self):
        res = self.client.get(f"{FLAGS}{self.flag.pk}/")
        for key in ("source", "title", "detail", "detected_on", "category_display",
                    "severity_display", "plan_label", "farm_name"):
            self.assertIn(key, res.data)
        self.assertEqual(res.data["source"], "open-task")


class OverviewApiTests(TestCase):

    def setUp(self):
        self.farmer = make_farmer()
        self.farm = make_farm(self.farmer)
        self.client = auth_client(self.farmer)

    def test_overview_requires_authentication(self):
        res = APIClient().get(OVERVIEW)
        self.assertEqual(res.status_code, 401)

    def test_empty_account_returns_honest_zeroes_and_null_projection(self):
        res = self.client.get(OVERVIEW)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["plans_total"], 0)
        self.assertEqual(res.data["open_flags"], 0)
        self.assertIsNone(res.data["projected_total_q"])
        self.assertIn("own inputs", res.data["projected_reason"])
        self.assertIsNone(res.data["harvest_total_q"])

    def test_overview_aggregates_real_rows(self):
        plan = make_plan(self.farmer, self.farm)
        services.compute_projection(plan_id=plan.pk)
        FarmTask.objects.create(farmer=self.farmer, farm=self.farm, title="Late task",
                                due_date=timezone.localdate() - timedelta(days=1))
        services.refresh_risk_flags(plan, self.farmer)
        make_entry(plan, quantity_quintal=Decimal("7.000"))
        res = self.client.get(OVERVIEW)
        self.assertEqual(res.data["plans_total"], 1)
        self.assertEqual(res.data["plans_by_status"]["draft"], 1)
        self.assertEqual(Decimal(res.data["projected_total_q"]), Decimal("40.000"))
        self.assertEqual(res.data["open_flags"], 1)
        self.assertEqual(res.data["open_flags_by_severity"]["watch"], 1)
        self.assertEqual(res.data["harvest_records"], 1)
        self.assertEqual(Decimal(res.data["harvest_total_q"]), Decimal("7.000"))
        self.assertEqual(len(res.data["recent_flags"]), 1)

    def test_overview_never_sees_another_farmers_numbers(self):
        other = make_farmer("otherfarmer")
        other_plan = make_plan(other, make_farm(other, "Their Field"))
        services.compute_projection(plan_id=other_plan.pk)
        res = self.client.get(OVERVIEW)
        self.assertEqual(res.data["plans_total"], 0)
        self.assertIsNone(res.data["projected_total_q"])


class UrlAndEnvelopeTests(TestCase):
    """The router mounts under /api/v1/planning/ and errors use the shared envelope."""

    def setUp(self):
        self.farmer = make_farmer()
        self.client = auth_client(self.farmer)

    def test_router_api_root_lists_planning_paths(self):
        res = self.client.get("/api/v1/planning/plans/")
        self.assertEqual(res.status_code, 200)

    def test_validation_error_uses_the_standard_envelope(self):
        res = self.client.post(PLANS, {}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.data["success"])
        self.assertEqual(res.data["error"]["code"], "validation_error")
        self.assertIn("farm", res.data["error"]["errors"])

    def test_permission_denied_carries_a_readable_message(self):
        buyer = make_user("buyer3")
        revoke_role(buyer, Role.FARMER)
        grant_role(buyer, Role.BUYER)
        client = auth_client(buyer)
        res = client.post(PLANS, {}, format="json")
        self.assertEqual(res.status_code, 403)
        self.assertIn("Farmer workspace", res.data["error"]["message"])
