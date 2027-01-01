"""AI Farm Action Planner tests.

The three things this suite exists to prove, because they are the three claims the product
brief makes about this module:

1. **No fabrication.** A cost band equals the farmer's own ledger numbers, or the cost fields
   are null and `cost_unavailable_reason` names the missing records. A weather action needs a
   fresh cached row. A missing soil test is reported as a gap, never as a guess.
2. **A decision is durable.** Accepting creates a real `FarmTask` in a transaction, dismissing
   suppresses the suggestion on the next run, scheduling survives a refresh, and recording an
   outcome changes what the next plan says about that exact action.
3. **Authorization is server-side.** A caller without the Farmer grant gets 403; a foreign
   farm, crop or action id gets 404 (never a 403 that confirms it exists); `GET plan/` writes
   nothing.

No test touches the network; the planner has no live integration to miss.
"""
import re
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import connection
from django.utils import timezone
from django.test import TestCase

from accounts.models import Role
from accounts.services import grant_role, revoke_role
from action_planner import services
from action_planner.models import FarmAction
from calendar_tasks.models import FarmTask
from core.factories import auth_client, make_user
from crops.models import Crop
from disease_detection.models import Prediction
from farm_finance.models import Transaction
from farms.models import Farm
from irrigation.models import IrrigationSchedule
from marketplace.models import ProduceListing
from notifications.models import Notification
from soil.models import SoilTest
from weather.models import WeatherAlert, WeatherRecord


class PlannerTestCase(TestCase):
    """Shared fixtures and the small factories every subclass needs."""

    def setUp(self):
        # DRF throttling counters live in the shared cache and are not rolled back per test.
        cache.clear()
        self.today = timezone.localdate()
        self.user = make_user("planner_maya")
        self.other = make_user("planner_ravi")
        self.farm = self._farm(self.user, "North field")
        self.other_farm = self._farm(self.other, "Ravi plot")

    # ------------------------------------------------------------------ factories

    def _farm(self, owner, name, **fields):
        return Farm.objects.create(
            owner=owner, name=name, location="Somewhere", area=Decimal("2.0"),
            area_unit="acre", soil_type="loamy", irrigation_method="drip", **fields)

    def _crop(self, farm, name="Cotton", status=Crop.Status.ACTIVE, planted_days=40,
              harvest_days=30, **fields):
        return Crop.objects.create(
            farm=farm, crop_name=name, variety="Bt", season="kharif", status=status,
            planted_date=self.today - timedelta(days=planted_days) if planted_days is not None else None,
            expected_harvest_date=self.today + timedelta(days=harvest_days) if harvest_days is not None else None,
            area=Decimal("1.0"), area_unit="acre", **fields)

    def _soil(self, farm, days_ago=30, **overrides):
        values = {
            "ph": Decimal("6.8"), "nitrogen": Decimal("60"), "phosphorus": Decimal("18"),
            "potassium": Decimal("180"), "organic_carbon": Decimal("0.65"),
            "sulfur": Decimal("14"), "zinc": Decimal("0.8"), "iron": Decimal("3.5"),
            "ec": Decimal("1.2"),
        }
        values.update(overrides)
        return SoilTest.objects.create(
            farmer=farm.owner, farm=farm, lab_name="District lab",
            test_date=self.today - timedelta(days=days_ago), **values)

    def _expense(self, farmer, farm, category, amount, days_ago=10, crop=None):
        return Transaction.objects.create(
            farmer=farmer, farm=farm, crop=crop, type=Transaction.Type.EXPENSE,
            category=category, amount=Decimal(str(amount)),
            date=self.today - timedelta(days=days_ago), description="test line")

    def _weather(self, farm, fetched_hours_ago=1, daily=None):
        return WeatherRecord.objects.create(
            farm=farm, latitude=Decimal("21.0"), longitude=Decimal("72.0"),
            current={"temp_c": 29.5, "precip_mm": 0, "weather_text": "Partly cloudy"},
            daily=daily if daily is not None else [
                {"date": (self.today + timedelta(days=offset)).isoformat(),
                 "temp_max_c": 33.0, "temp_min_c": 22.0, "precip_mm": 2.0,
                 "weather_code": 1, "weather_text": "Mainly clear"}
                for offset in range(7)],
            fetched_at=timezone.now() - timedelta(hours=fetched_hours_ago))

    def _alert(self, farm, alert_type="heavy_rain", severity="high", message="Heavy rain likely"):
        return WeatherAlert.objects.create(
            farmer=farm.owner, farm=farm, alert_type=alert_type, severity=severity,
            message=message, date_bucket=self.today)

    # Farmer-facing prose is read by a farmer, not a debugger: no code identifiers, no
    # machine pluralisation. Checked on every generation so each rule branch covers itself.
    PROSE_LEAKS = re.compile(r"day\(s\)|SOIL_RANGES|[a-z_]+\.[a-z_]+\(")
    PROSE_FIELDS = ("title", "reason", "detail", "timing_note", "confidence_reason",
                    "warning", "staleness_note", "cost_unavailable_reason", "cost_basis",
                    "outcome_context")

    def _generate(self, farm=None, crop=None):
        result = services.generate(self.user, farm=farm, crop=crop)
        self._assert_farmer_facing_prose(result)
        return result

    def _assert_farmer_facing_prose(self, result):
        for action in result["actions"]:
            for field in self.PROSE_FIELDS:
                self.assertIsNone(self.PROSE_LEAKS.search(getattr(action, field) or ""),
                                  f"{action.rule_key}.{field} leaks developer wording")

    def _keys(self, result):
        return sorted(action.rule_key for action in result["actions"])

    def _find(self, result, key):
        return next((a for a in result["actions"] if a.rule_key == key), None)


# --------------------------------------------------------------------- rule behaviour


class SoilRulesTest(PlannerTestCase):
    def test_no_soil_test_becomes_an_action_and_never_a_guess(self):
        self._crop(self.farm)
        result = self._generate(farm=self.farm)
        action = self._find(result, "soil.no_test")
        self.assertIsNotNone(action)
        self.assertEqual(action.priority, "high")
        self.assertEqual(action.confidence, "high")
        self.assertIsNone(action.cost_min)
        self.assertIsNone(action.cost_max)
        self.assertTrue(action.cost_unavailable_reason)
        self.assertIn("soil_soiltest", action.source_tables)
        self.assertEqual(list(action.supporting_data), ["soil_tests_on_file", "farm"])

    def test_low_nitrogen_quotes_the_measured_value(self):
        self._soil(self.farm, nitrogen=Decimal("22"))
        self._crop(self.farm)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        self.assertIsNotNone(action)
        self.assertEqual(Decimal(str(action.supporting_data["measured"])), Decimal("22"))
        self.assertEqual(Decimal(str(action.supporting_data["low_limit"])), Decimal("40"))
        self.assertIn("low limit this app rates soil against", action.reason)
        self.assertNotIn("SOIL_RANGES", action.reason)
        self.assertEqual(action.task_type, FarmTask.TaskType.FERTILIZING)

    def test_healthy_soil_produces_no_nutrient_actions(self):
        self._soil(self.farm)
        self._crop(self.farm)
        result = self._generate(farm=self.farm)
        self.assertFalse([k for k in self._keys(result) if k.startswith("soil.")
                          and not k.endswith("retest")])

    def test_a_one_year_old_test_is_stale_and_lowers_confidence(self):
        self._soil(self.farm, days_ago=services.SOIL_FRESH_DAYS + 20, nitrogen=Decimal("20"))
        self._crop(self.farm)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        self.assertTrue(action.is_stale)
        self.assertEqual(action.confidence, FarmAction.Confidence.LOW)
        self.assertIn(str(services.SOIL_FRESH_DAYS), action.confidence_reason)
        self.assertTrue(action.staleness_note)

    def test_a_two_year_old_test_asks_for_a_retest_as_high_priority(self):
        self._soil(self.farm, days_ago=services.SOIL_EXPIRED_DAYS + 30)
        self._crop(self.farm)
        result = self._generate(farm=self.farm)
        action = self._find(result, "soil.retest")
        self.assertIsNotNone(action)
        self.assertEqual(action.priority, "high")
        gaps = [gap for gap in result["data_gaps"] if gap["source"] == "soil"]
        self.assertEqual(gaps[0]["state"], "expired")

    def test_acidic_soil_suggests_lime_with_a_warning(self):
        self._soil(self.farm, ph=Decimal("4.9"))
        self._crop(self.farm)
        action = self._find(self._generate(farm=self.farm), "soil.ph_acidic")
        self.assertIsNotNone(action)
        self.assertTrue(action.warning)
        self.assertIn("ph", action.supporting_data)

    def test_sodic_soil_is_high_priority(self):
        self._soil(self.farm, ec=Decimal("5.5"))
        self._crop(self.farm)
        action = self._find(self._generate(farm=self.farm), "soil.ec_saline")
        self.assertIsNotNone(action)
        self.assertEqual(action.priority, "high")


class CostBandTest(PlannerTestCase):
    """The cost band is the farmer's own numbers, or it is empty with a reason."""

    def test_band_equals_the_recorded_expense_range(self):
        self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        self._expense(self.user, self.farm, "fertilizer", 1200, days_ago=40)
        self._expense(self.user, self.farm, "fertilizer", 3400, days_ago=12)
        self._expense(self.user, self.farm, "fertilizer", 2600, days_ago=3)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        self.assertEqual(action.cost_min, Decimal("1200.00"))
        self.assertEqual(action.cost_max, Decimal("3400.00"))
        self.assertIn("3", action.cost_basis)
        self.assertEqual(action.currency, "INR")

    def test_a_single_bill_is_labelled_low_confidence(self):
        self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        self._expense(self.user, self.farm, "fertilizer", 2000)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        self.assertEqual(action.cost_min, action.cost_max)
        self.assertIn("One 'fertilizer' expense", action.cost_basis)

    def test_another_farm_in_the_ledger_is_named_in_the_basis(self):
        other = self._farm(self.user, "South field")
        self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        self._expense(self.user, other, "fertilizer", 900)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        self.assertIn("your whole ledger", action.cost_basis)

    def test_no_ledger_rows_leaves_the_cost_empty_with_a_reason(self):
        self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        self.assertIsNone(action.cost_min)
        self.assertIn("fertilizer", action.cost_unavailable_reason)

    def test_another_farmers_expense_is_never_used(self):
        self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        self._expense(self.other, self.other_farm, "fertilizer", 50000)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        self.assertIsNone(action.cost_max)


class StageAndHarvestTest(PlannerTestCase):
    def test_stage_is_derived_arithmetic_and_says_so(self):
        crop = self._crop(self.farm, planted_days=30, harvest_days=90)
        stage = services.crop_stage(crop, self.today)
        self.assertEqual(stage["stage"], "vegetative")
        self.assertEqual(stage["days_since_planting"], 30)
        self.assertIn("not a crop-growth model", stage["basis"])

    def test_a_missing_sowing_date_is_reported_not_assumed(self):
        crop = self._crop(self.farm, planted_days=None, harvest_days=40)
        stage = services.crop_stage(crop, self.today)
        self.assertIsNone(stage["stage"])
        self.assertIn("planted_date", stage["missing"])
        result = self._generate(farm=self.farm, crop=crop)
        self.assertIn("crop_stage", [gap["source"] for gap in result["data_gaps"]])

    def test_harvest_inside_the_window_opens_the_action(self):
        crop = self._crop(self.farm, harvest_days=5)
        self._soil(self.farm)
        action = self._find(self._generate(farm=self.farm, crop=crop), "harvest.window_open")
        self.assertIsNotNone(action)
        self.assertEqual(action.task_type, FarmTask.TaskType.HARVESTING)
        self.assertEqual(action.crop_id, crop.pk)

    def test_harvest_outside_the_window_is_quiet(self):
        crop = self._crop(self.farm, harvest_days=90)
        self._soil(self.farm)
        result = self._generate(farm=self.farm, crop=crop)
        self.assertIsNone(self._find(result, "harvest.window_open"))

    def test_a_crop_row_with_no_active_crop_asks_to_record_one(self):
        Crop.objects.filter(farm=self.farm).delete()
        action = self._find(self._generate(farm=self.farm), "crop.none_active")
        self.assertIsNotNone(action)
        self.assertEqual(action.priority, "high")

    def test_listing_is_prompted_before_harvest_only_when_none_is_open(self):
        crop = self._crop(self.farm, harvest_days=4)
        self._soil(self.farm)
        self.assertIsNotNone(self._find(self._generate(farm=self.farm, crop=crop),
                                        "market.prepare_listing"))
        ProduceListing.objects.create(
            seller=self.user, farm=self.farm, crop_name="Cotton",
            quantity=Decimal("10"), unit=ProduceListing.Unit.QUINTAL,
            price_per_unit=Decimal("6000"), location="Test village", state="Gujarat",
            status=ProduceListing.Status.AVAILABLE)
        self.assertIsNone(self._find(self._generate(farm=self.farm, crop=crop),
                                     "market.prepare_listing"))


class WeatherAndTaskRulesTest(PlannerTestCase):
    def test_fresh_high_alert_becomes_a_high_priority_action(self):
        self._soil(self.farm)
        self._crop(self.farm)
        self._weather(self.farm, fetched_hours_ago=2)
        self._alert(self.farm, "heavy_rain", "high")
        action = self._find(self._generate(farm=self.farm), "weather.heavy_rain")
        self.assertIsNotNone(action)
        self.assertEqual(action.priority, "high")
        self.assertIn("not an official", action.warning)

    def test_a_stale_forecast_produces_no_weather_action_and_says_why(self):
        self._soil(self.farm)
        self._crop(self.farm)
        self._weather(self.farm, fetched_hours_ago=services.WEATHER_FRESH_HOURS + 20)
        self._alert(self.farm)
        result = self._generate(farm=self.farm)
        self.assertFalse([k for k in self._keys(result) if k.startswith("weather.")])
        gap = [g for g in result["data_gaps"] if g["source"] == "weather"]
        self.assertEqual(gap[0]["state"], "stale")
        self.assertEqual(gap[0]["farm"], "North field")
        self.assertIn("North field", gap[0]["detail"])

    def test_no_cached_forecast_is_a_gap_not_an_invented_sky(self):
        self._soil(self.farm)
        self._crop(self.farm)
        result = self._generate(farm=self.farm)
        gap = [g for g in result["data_gaps"] if g["source"] == "weather"]
        self.assertEqual(gap[0]["state"], "missing")
        self.assertIn("will not mention rain", gap[0]["detail"])
        # a multi-farm plan has to say which farm is short of data
        self.assertEqual(gap[0]["farm"], "North field")
        self.assertIn("North field", gap[0]["detail"])

    def test_dry_forecast_window_suggests_sticking_to_the_schedule(self):
        self._soil(self.farm)
        self._crop(self.farm)
        self._weather(self.farm, daily=[
            {"date": (self.today + timedelta(days=offset)).isoformat(),
             "temp_max_c": 36.0, "precip_mm": 0.0, "weather_code": 0} for offset in range(7)])
        self.assertIsNotNone(self._find(self._generate(farm=self.farm),
                                        "weather.no_rain_expected"))

    def test_overdue_irrigation_and_overdue_task_both_surface(self):
        self._soil(self.farm)
        crop = self._crop(self.farm)
        IrrigationSchedule.objects.create(
            farmer=self.user, farm=self.farm, crop=crop, method="drip", frequency_days=5,
            next_due_date=self.today - timedelta(days=1), active=True)
        FarmTask.objects.create(
            farmer=self.user, farm=self.farm, crop=crop, title="Scout for aphids",
            task_type=FarmTask.TaskType.PEST_MONITORING, due_date=self.today - timedelta(days=4),
            priority=FarmTask.Priority.HIGH)
        result = self._generate(farm=self.farm)
        self.assertTrue(any(k.startswith("irrigation.due.") for k in self._keys(result)))
        self.assertTrue(any(k.startswith("task.overdue.") for k in self._keys(result)))

    def test_an_overdue_task_is_not_re_suggested_for_a_later_date(self):
        self._soil(self.farm)
        crop = self._crop(self.farm)
        FarmTask.objects.create(
            farmer=self.user, farm=self.farm, crop=crop, title="Scout for aphids",
            task_type=FarmTask.TaskType.PEST_MONITORING, due_date=self.today - timedelta(days=4),
            priority=FarmTask.Priority.HIGH)
        action = next(a for a in self._generate(farm=self.farm)["actions"]
                      if a.rule_key.startswith("task.overdue."))
        self.assertEqual(action.suggested_date, self.today)
        self.assertIn("missed its own due date", action.timing_note)

    def test_a_task_the_planner_itself_created_is_not_bounced_back_as_overdue(self):
        self._soil(self.farm)
        crop = self._crop(self.farm, harvest_days=6)
        result = self._generate(farm=self.farm, crop=crop)
        action = self._find(result, "harvest.window_open")
        self.assertIsNotNone(action)
        accepted = services.accept(self.user, action)
        task = accepted.task
        task.due_date = self.today - timedelta(days=9)
        task.save()
        again = self._generate(farm=self.farm, crop=crop)
        self.assertFalse([key for key in self._keys(again) if key.startswith("task.overdue.")])
        # an unrelated overdue task the farmer wrote themselves still does surface
        FarmTask.objects.create(
            farmer=self.user, farm=self.farm, title="Fix the bund",
            due_date=self.today - timedelta(days=3))
        self.assertTrue(any(key.startswith("task.overdue.")
                            for key in self._keys(self._generate(farm=self.farm))))


class HealthEscalationTest(PlannerTestCase):
    def _prediction(self, status, confidence=None, disease=""):
        from django.core.files.base import ContentFile

        row = Prediction(farmer=self.user, crop_hint="cotton", status=status,
                        disease_name=disease, confidence=confidence)
        row.image.save("leaf.jpg", ContentFile(b"fake"), save=False)
        row.save()
        return row

    def test_analysis_that_could_not_run_escalates_to_an_expert(self):
        self._soil(self.farm)
        self._crop(self.farm)
        self._prediction(Prediction.Status.MODEL_UNAVAILABLE)
        action = self._find(self._generate(farm=self.farm), "health.expert_review")
        self.assertIsNotNone(action)
        self.assertEqual(action.priority, "high")
        self.assertIn("never guesses a disease", action.warning)

    def test_a_low_confidence_diagnosis_asks_for_a_second_opinion(self):
        self._soil(self.farm)
        self._crop(self.farm)
        self._prediction(Prediction.Status.OK, confidence=Decimal("0.31"),
                         disease="Bacterial blight")
        action = self._find(self._generate(farm=self.farm), "health.uncertain_diagnosis")
        self.assertIsNotNone(action)
        self.assertEqual(action.confidence, "low")

    def test_a_confident_diagnosis_produces_no_escalation(self):
        self._soil(self.farm)
        self._crop(self.farm)
        self._prediction(Prediction.Status.OK, confidence=Decimal("0.94"), disease="Leaf spot")
        result = self._generate(farm=self.farm)
        self.assertIsNone(self._find(result, "health.uncertain_diagnosis"))
        self.assertIsNone(self._find(result, "health.expert_review"))


# ---------------------------------------------------------------- idempotency + memory


class GenerationLifecycleTest(PlannerTestCase):
    def test_generating_twice_creates_nothing_new(self):
        self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        first = self._generate(farm=self.farm)
        count = FarmAction.objects.filter(farmer=self.user).count()
        second = self._generate(farm=self.farm)
        self.assertEqual(FarmAction.objects.filter(farmer=self.user).count(), count)
        self.assertEqual(second["counts"]["newly_created"], 0)
        self.assertGreater(first["counts"]["newly_created"], 0)

    def test_refresh_updates_the_evidence_under_an_open_action(self):
        soil = self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        self._generate(farm=self.farm)
        soil.nitrogen = Decimal("95")
        soil.save()
        result = self._generate(farm=self.farm)
        action = self._find(result, "soil.nitrogen_low")
        self.assertIsNone(action, "the corrected measurement must retire the old suggestion")
        self.assertIsNone(FarmAction.objects.filter(
            farmer=self.user, rule_key="soil.nitrogen_low", status="pending").first())

    def test_dismissal_suppresses_the_next_generation(self):
        self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        result = self._generate(farm=self.farm)
        action = self._find(result, "soil.nitrogen_low")
        services.dismiss(self.user, action, "already applied last week")
        again = self._generate(farm=self.farm)
        self.assertIsNone(self._find(again, "soil.nitrogen_low"))
        self.assertEqual(again["counts"]["suppressed_dismissed"], 1)
        self.assertEqual(again["suppressed"][0]["rule_key"], "soil.nitrogen_low")

    def test_reopen_brings_a_dismissed_suggestion_back(self):
        self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        services.dismiss(self.user, action, "not now")
        services.reopen(self.user, action)
        self.assertEqual(FarmAction.objects.get(pk=action.pk).status,
                         FarmAction.Status.PENDING)
        again = self._generate(farm=self.farm)
        self.assertEqual(again["counts"]["suppressed_dismissed"], 0)
        self.assertIsNotNone(self._find(again, "soil.nitrogen_low"))

    def test_an_accepted_action_is_never_duplicated(self):
        self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        services.accept(self.user, action, due_date=self.today + timedelta(days=2))
        again = self._generate(farm=self.farm)
        rows = FarmAction.objects.filter(farmer=self.user, rule_key="soil.nitrogen_low")
        self.assertEqual(rows.count(), 1, "the same advice must not appear twice")
        self.assertEqual(rows.first().status, FarmAction.Status.ACCEPTED)
        self.assertEqual(again["counts"]["newly_created"], 0)

    def test_a_suggestion_left_past_its_window_expires(self):
        self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        action.status = FarmAction.Status.PENDING
        action.suggested_date = self.today - timedelta(days=services.EXPIRE_AFTER_DAYS + 5)
        action.save()
        result = self._generate(farm=self.farm)
        self.assertEqual(result["counts"]["expired"], 1)
        self.assertEqual(FarmAction.objects.get(pk=action.pk).status, FarmAction.Status.EXPIRED)

    def test_a_recorded_no_change_outcome_is_quoted_next_time(self):
        self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        accepted = services.accept(self.user, action, due_date=self.today)
        accepted.task.status = FarmTask.Status.COMPLETED
        accepted.task.completed_at = timezone.now()
        accepted.task.save()
        services.record_outcome(self.user, accepted, FarmAction.Outcome.NO_CHANGE,
                                "top-dressed, no visible difference")
        again = self._generate(farm=self.farm)
        fresh = self._find(again, "soil.nitrogen_low")
        self.assertIsNotNone(fresh, "the shortage is still measured, so the advice still stands")
        self.assertIn("did not help", fresh.confidence_reason)
        self.assertEqual(fresh.confidence, FarmAction.Confidence.LOW)
        self.assertIn("did not visibly change", fresh.outcome_context)
        self.assertIn("top-dressed, no visible difference", fresh.outcome_context)

    def test_a_recorded_improvement_raises_confidence(self):
        self._soil(self.farm, nitrogen=Decimal("20"))
        self._crop(self.farm)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        accepted = services.accept(self.user, action, due_date=self.today)
        accepted.task.status = FarmTask.Status.COMPLETED
        accepted.task.completed_at = timezone.now()
        accepted.task.save()
        services.record_outcome(self.user, accepted, FarmAction.Outcome.IMPROVED, "leaf colour back")
        fresh = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        self.assertEqual(fresh.confidence, FarmAction.Confidence.HIGH)
        self.assertIn("improved the situation before", fresh.confidence_reason)

    def test_an_improvement_outcome_also_asks_for_a_review_of_what_did_not_work(self):
        self._soil(self.farm, nitrogen=Decimal("20"))
        crop = self._crop(self.farm)
        action = self._find(self._generate(farm=self.farm), "soil.nitrogen_low")
        accepted = services.accept(self.user, action, due_date=self.today)
        accepted.task.status = FarmTask.Status.COMPLETED
        accepted.task.completed_at = timezone.now()
        accepted.task.save()
        services.record_outcome(self.user, accepted, FarmAction.Outcome.WORSE, "yellowed further")
        keys = self._keys(self._generate(farm=self.farm, crop=crop))
        self.assertTrue(any(key.startswith("outcome.review.") for key in keys))


# ------------------------------------------------------------------- the transitions


class TransitionTest(PlannerTestCase):
    def setUp(self):
        super().setUp()
        self.soil = self._soil(self.farm, nitrogen=Decimal("18"))
        self.crop = self._crop(self.farm)
        self.action = self._find(self._generate(farm=self.farm, crop=self.crop),
                                 "soil.nitrogen_low")
        self.assertIsNotNone(self.action)

    def _reload(self):
        return FarmAction.objects.get(pk=self.action.pk)

    def test_accept_creates_a_real_calendar_task(self):
        due = self.today + timedelta(days=3)
        accepted = services.accept(self.user, self.action, due_date=due.isoformat())
        task = FarmTask.objects.get(pk=accepted.task_id)
        self.assertEqual(task.farmer, self.user)
        self.assertEqual(task.farm, self.farm)
        self.assertEqual(task.crop, self.crop)
        self.assertEqual(task.due_date, due)
        self.assertEqual(task.task_type, FarmTask.TaskType.FERTILIZING)
        self.assertEqual(task.priority, accepted.priority)
        self.assertIn(self.action.rule_key, task.description)
        self.assertIn("Confidence:", task.description)
        self.assertEqual(self._reload().status, FarmAction.Status.ACCEPTED)
        self.assertIsNotNone(self._reload().decided_at)

    def test_accept_notifies_the_farmer(self):
        services.accept(self.user, self.action, due_date=self.today.isoformat())
        self.assertTrue(Notification.objects.filter(
            user=self.user, category="planner").exists())

    def test_accepting_an_overdue_task_suggestion_re_dates_the_task_instead_of_duplicating_it(self):
        overdue = FarmTask.objects.create(
            farmer=self.user, farm=self.farm, crop=self.crop, title="Repair the pump",
            due_date=self.today - timedelta(days=5))
        action = self._find(self._generate(farm=self.farm), f"task.overdue.{overdue.pk}")
        self.assertIsNotNone(action)
        due = self.today + timedelta(days=1)
        accepted = services.accept(self.user, action, due_date=due.isoformat())
        self.assertEqual(accepted.task_id, overdue.pk)
        overdue.refresh_from_db()
        self.assertEqual(overdue.due_date, due)
        self.assertEqual(overdue.title, "Repair the pump")
        # the farmer's own task list still holds exactly one "Repair the pump" row
        self.assertEqual(FarmTask.objects.filter(farmer=self.user, title="Repair the pump").count(), 1)

    def test_accept_falls_back_to_the_suggested_date(self):
        accepted = services.accept(self.user, self.action)
        self.assertEqual(accepted.task.due_date, accepted.suggested_date)

    def test_accepting_twice_is_refused_and_creates_one_task_only(self):
        with self.assertRaises(services.PlannerError) as ctx:
            services.accept(self.user, self._reload())
            services.accept(self.user, self._reload())
        self.assertEqual(ctx.exception.code, "already_accepted")
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertEqual(FarmTask.objects.filter(farmer=self.user).count(), 1)

    def test_accept_with_a_past_date_is_refused(self):
        with self.assertRaises(services.PlannerError) as ctx:
            services.accept(self.user, self._reload(),
                            due_date=(self.today - timedelta(days=1)).isoformat())
        self.assertEqual(ctx.exception.code, "date_in_past")
        self.assertEqual(FarmTask.objects.filter(farmer=self.user).count(), 0)

    def test_accept_uses_the_scheduled_date_when_none_is_given(self):
        when = self.today + timedelta(days=9)
        services.schedule(self.user, self._reload(), when.isoformat())
        accepted = services.accept(self.user, self._reload())
        self.assertEqual(accepted.task.due_date, when)

    def test_schedule_rejects_a_malformed_date(self):
        with self.assertRaises(services.PlannerError) as ctx:
            services.schedule(self.user, self._reload(), "tomorrow-ish")
        self.assertEqual(ctx.exception.code, "invalid_date")

    def test_schedule_rejects_the_past(self):
        with self.assertRaises(services.PlannerError) as ctx:
            services.schedule(self.user, self._reload(),
                              (self.today - timedelta(days=2)).isoformat())
        self.assertEqual(ctx.exception.code, "date_in_past")

    def test_dismissing_an_accepted_action_is_refused(self):
        services.accept(self.user, self._reload())
        with self.assertRaises(services.PlannerError) as ctx:
            services.dismiss(self.user, self._reload(), "changed my mind")
        self.assertEqual(ctx.exception.code, "already_accepted")

    def test_outcome_needs_a_completed_task_first(self):
        accepted = services.accept(self.user, self._reload())
        with self.assertRaises(services.PlannerError) as ctx:
            services.record_outcome(self.user, accepted, FarmAction.Outcome.IMPROVED)
        self.assertEqual(ctx.exception.code, "task_open")

    def test_outcome_needs_an_accepted_action(self):
        with self.assertRaises(services.PlannerError) as ctx:
            services.record_outcome(self.user, self._reload(), FarmAction.Outcome.IMPROVED)
        self.assertEqual(ctx.exception.code, "not_accepted")

    def test_outcome_rejects_an_unknown_value(self):
        accepted = services.accept(self.user, self._reload())
        accepted.task.status = FarmTask.Status.COMPLETED
        accepted.task.completed_at = timezone.now()
        accepted.task.save()
        with self.assertRaises(services.PlannerError) as ctx:
            services.record_outcome(self.user, accepted, "meh")
        self.assertEqual(ctx.exception.code, "invalid_outcome")

    def test_outcome_records_and_stamps(self):
        accepted = services.accept(self.user, self._reload())
        accepted.task.status = FarmTask.Status.COMPLETED
        accepted.task.completed_at = timezone.now()
        accepted.task.save()
        scored = services.record_outcome(self.user, accepted, FarmAction.Outcome.IMPROVED,
                                         "new growth in a week")
        self.assertEqual(scored.outcome, FarmAction.Outcome.IMPROVED)
        self.assertEqual(scored.outcome_note, "new growth in a week")
        self.assertIsNotNone(scored.outcome_recorded_at)

    def test_a_service_transition_never_leaves_a_half_written_task(self):
        """A refused accept must not create the task either (transaction boundary)."""
        before = FarmTask.objects.count()
        with self.assertRaises(services.PlannerError):
            services.accept(self.user, self._reload(), due_date="2000-01-01")
        self.assertEqual(FarmTask.objects.count(), before)


# ------------------------------------------------------------------------ the API


class PlannerApiTest(PlannerTestCase):
    def setUp(self):
        super().setUp()
        self.client = auth_client(self.user)
        self.soil = self._soil(self.farm, nitrogen=Decimal("18"))
        self.crop = self._crop(self.farm)

    def get(self, path):
        return self.client.get(path)

    def post(self, path, data=None):
        return self.client.post(path, data or {}, format="json")

    def test_unauthenticated_plan_is_401(self):
        self.client.credentials()
        self.assertEqual(self.get("/api/v1/planner/plan/").status_code, 401)

    def test_without_the_farmer_grant_plan_is_403(self):
        revoke_role(self.user, Role.FARMER)
        response = self.get("/api/v1/planner/plan/")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["error"]["code"], "workspace_not_granted")

    def test_without_the_farmer_grant_generate_is_403(self):
        revoke_role(self.user, Role.FARMER)
        self.assertEqual(self.post("/api/v1/planner/generate/",
                                   {"farm": self.farm.pk}).status_code, 403)
        self.assertEqual(FarmAction.objects.count(), 0)

    def test_plan_get_writes_nothing(self):
        FarmAction.objects.all().delete()
        response = self.get("/api/v1/planner/plan/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(FarmAction.objects.count(), 0)

    def test_generate_persists_and_answers_with_the_envelope(self):
        response = self.post("/api/v1/planner/generate/", {"farm": self.farm.pk})
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["success"])
        self.assertGreater(response.data["counts"]["newly_created"], 0)
        self.assertEqual(FarmAction.objects.filter(farmer=self.user).count(),
                         len(response.data["actions"]))
        self.assertEqual(response.data["rule_version"], services.RULE_VERSION)

    def test_a_card_carries_every_field_the_brief_asks_for(self):
        self.post("/api/v1/planner/generate/", {"farm": self.farm.pk})
        action = self.get("/api/v1/planner/plan/").data["actions"][0]
        for field in ("title", "farm", "crop", "reason", "supporting_data", "priority",
                      "suggested_date", "timing_note", "cost_min", "cost_max",
                      "cost_unavailable_reason", "confidence", "confidence_reason",
                      "data_as_of", "method", "method_label", "warning", "status",
                      "outcome", "outcome_context", "source_tables", "link"):
            self.assertIn(field, action)

    def test_unknown_farm_is_404(self):
        response = self.get("/api/v1/planner/plan/?farm=999999")
        self.assertEqual(response.status_code, 404)

    def test_anotherfarmers_farm_is_404_not_403(self):
        response = self.get(f"/api/v1/planner/plan/?farm={self.other_farm.pk}")
        self.assertEqual(response.status_code, 404)

    def test_anotherfarmers_action_id_is_404(self):
        foreign = FarmAction.objects.create(
            farmer=self.other, farm=self.other_farm, rule_key="soil.no_test",
            title="Not yours", priority="high")
        for action in ("accept", "dismiss", "schedule", "reopen", "outcome"):
            response = self.post(f"/api/v1/planner/actions/{foreign.pk}/{action}/",
                                 {"reason": "x", "date": self.today.isoformat(),
                                  "outcome": "improved"})
            self.assertEqual(response.status_code, 404, action)

    def test_accept_through_the_api_links_the_task(self):
        self.post("/api/v1/planner/generate/", {"farm": self.farm.pk})
        action = self.get("/api/v1/planner/plan/").data["actions"][0]
        response = self.post(f"/api/v1/planner/actions/{action['id']}/accept/",
                             {"due_date": (self.today + timedelta(days=2)).isoformat()})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["action"]["status"], "accepted")
        self.assertIsNotNone(response.data["action"]["task"]["id"])
        self.assertEqual(FarmTask.objects.filter(farmer=self.user).count(), 1)

    def test_accept_twice_through_the_api_is_409(self):
        self.post("/api/v1/planner/generate/", {"farm": self.farm.pk})
        action = self.get("/api/v1/planner/plan/").data["actions"][0]
        first = self.post(f"/api/v1/planner/actions/{action['id']}/accept/", {})
        self.assertEqual(first.status_code, 200)
        second = self.post(f"/api/v1/planner/actions/{action['id']}/accept/", {})
        self.assertEqual(second.status_code, 409)
        self.assertEqual(second.data["error"]["code"], "already_accepted")

    def test_dismiss_without_a_reason_is_a_validation_error(self):
        self.post("/api/v1/planner/generate/", {"farm": self.farm.pk})
        action = self.get("/api/v1/planner/plan/").data["actions"][0]
        response = self.post(f"/api/v1/planner/actions/{action['id']}/dismiss/", {})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(FarmAction.objects.get(pk=action["id"]).status, "pending")

    def test_schedule_then_accept_honours_the_picked_date(self):
        self.post("/api/v1/planner/generate/", {"farm": self.farm.pk})
        action = self.get("/api/v1/planner/plan/").data["actions"][0]
        when = (self.today + timedelta(days=6)).isoformat()
        scheduled = self.post(f"/api/v1/planner/actions/{action['id']}/schedule/", {"date": when})
        self.assertEqual(scheduled.status_code, 200)
        self.assertEqual(scheduled.data["action"]["status"], "scheduled")
        accepted = self.post(f"/api/v1/planner/actions/{action['id']}/accept/", {})
        self.assertEqual(accepted.data["action"]["task"]["due_date"], when)

    def test_actions_list_is_paginated_in_the_house_shape(self):
        self.post("/api/v1/planner/generate/", {"farm": self.farm.pk})
        response = self.get("/api/v1/planner/actions/")
        self.assertEqual(response.status_code, 200)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, response.data)

    def test_plan_can_filter_by_status(self):
        self.post("/api/v1/planner/generate/", {"farm": self.farm.pk})
        self.post("/api/v1/planner/generate/", {"farm": self.farm.pk})
        response = self.get("/api/v1/planner/plan/?status=dismissed")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["actions"], [])

    def test_sources_panel_names_the_tables_and_the_boundaries(self):
        response = self.get(f"/api/v1/planner/sources/?farm={self.farm.pk}")
        self.assertEqual(response.status_code, 200)
        tables = {row["table"] for row in response.data["sources"]}
        self.assertIn("soil_soiltest", tables)
        self.assertIn("farm_finance_transaction", tables)
        self.assertIn("action_planner_farmaction", tables)
        self.assertIn("other users' rows", response.data["never_reads"])
        self.assertEqual(response.data["windows"]["soil_fresh_days"], services.SOIL_FRESH_DAYS)

    def test_options_only_offers_this_account_records(self):
        response = self.get("/api/v1/planner/options/")
        self.assertEqual(response.status_code, 200)
        farm_ids = {row["id"] for row in response.data["farms"]}
        self.assertEqual(farm_ids, {self.farm.pk})
        self.assertNotIn(self.other_farm.pk, farm_ids)
        self.assertIn("improved", [row["value"] for row in response.data["outcomes"]])

    def test_outcomes_report_counts_the_callers_own_rows(self):
        self.post("/api/v1/planner/generate/", {"farm": self.farm.pk})
        actions = self.get("/api/v1/planner/plan/").data["actions"]
        self.post(f"/api/v1/planner/actions/{actions[0]['id']}/accept/", {})
        self.post(f"/api/v1/planner/actions/{actions[1]['id']}/dismiss/",
                  {"reason": "not relevant this season"})
        response = self.get("/api/v1/planner/outcomes/")
        self.assertEqual(response.status_code, 200)
        totals = response.data["totals"]
        self.assertEqual(totals["accepted"], 1)
        self.assertEqual(totals["dismissed"], 1)
        self.assertEqual(totals["suggested"], len(actions))
        self.assertIn("by_rule", response.data)

    def test_plan_exposes_the_data_gaps_that_block_better_advice(self):
        WeatherRecord.objects.filter(farm=self.farm).delete()
        Transaction.objects.filter(farmer=self.user).delete()
        response = self.get(f"/api/v1/planner/plan/?farm={self.farm.pk}")
        gap_sources = {row["source"]: row["state"] for row in response.data["data_gaps"]}
        self.assertEqual(gap_sources.get("weather"), "missing")
        self.assertEqual(gap_sources.get("farm_finance"), "missing")

    def test_crop_scoped_generation_keeps_crop_advice_on_the_right_crop(self):
        second = self._crop(self.farm, name="Wheat")
        response = self.post("/api/v1/planner/generate/",
                             {"farm": self.farm.pk, "crop": second.pk})
        self.assertEqual(response.status_code, 201)
        for action in response.data["actions"]:
            if action["crop"]:
                self.assertEqual(action["crop"], second.pk)

    def test_a_second_farmer_cannot_read_the_firsts_plan(self):
        self.post("/api/v1/planner/generate/", {"farm": self.farm.pk})
        other_client = auth_client(self.other)
        response = other_client.get("/api/v1/planner/plan/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["actions"], [])
        self.assertNotIn(self.farm.pk,
                         [row["id"] for row in other_client.get(
                             "/api/v1/planner/options/").data["farms"]])


class CardContentTest(PlannerTestCase):
    """Every card explains itself: reason, method, data stamp and a warning are not optional."""

    def setUp(self):
        super().setUp()
        self.soil = self._soil(self.farm, nitrogen=Decimal("18"), organic_carbon=Decimal("0.2"))
        self.crop = self._crop(self.farm, harvest_days=6)
        self._expense(self.user, self.farm, "labor", 1500, days_ago=20)
        self._expense(self.user, self.farm, "labor", 2800, days_ago=4)
        self.result = services.generate(self.user, farm=self.farm)

    def test_every_open_action_carries_the_required_explanation(self):
        agronomic = ("soil.", "irrigation.", "weather.", "harvest.", "health.", "market.")
        for action in self.result["actions"]:
            self.assertTrue(action.title, action.rule_key)
            self.assertTrue(action.reason, action.rule_key)
            self.assertTrue(action.detail, action.rule_key)
            self.assertTrue(action.method_label.startswith("documented rule"), action.rule_key)
            self.assertTrue(action.confidence_reason, action.rule_key)
            self.assertIn(action.confidence, ("high", "medium", "low"))
            self.assertTrue(action.source_tables, action.rule_key)
            self.assertTrue(action.timing_note, action.rule_key)
            self.assertTrue(
                action.has_cost_band or action.cost_unavailable_reason,
                f"{action.rule_key} must either quote a band or explain why it cannot")
            if action.rule_key.startswith(agronomic):
                # anything that touches the crop, the chemicals or the weather carries a caution
                self.assertTrue(action.warning, action.rule_key)
            else:
                self.assertIsNotNone(action.warning, action.rule_key)

    def test_harvest_card_carries_the_derived_stage_and_labor_band(self):
        action = self._find(self.result, "harvest.window_open")
        self.assertEqual(action.task_type, FarmTask.TaskType.HARVESTING)
        self.assertEqual(action.cost_min, Decimal("1500.00"))
        self.assertEqual(action.cost_max, Decimal("2800.00"))
        self.assertIn("Aligned to the harvest date you recorded", action.timing_note)
        self.assertEqual(action.crop_id, self.crop.pk)

    def test_organic_carbon_shortage_is_a_separate_card(self):
        action = self._find(self.result, "soil.organic_carbon_low")
        self.assertIsNotNone(action)
        self.assertEqual(action.supporting_data["field"], "organic_carbon")

    def test_actions_are_ordered_high_before_low(self):
        ranks = [action.priority_rank for action in self.result["actions"]]
        self.assertEqual(ranks, sorted(ranks))
