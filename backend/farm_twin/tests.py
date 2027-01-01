"""Smart Farm Digital Twin tests.

What this suite exists to prove, in the order the product brief asks for it:

1. **The picture is derived, not invented.** Tile areas are the farmer's recorded areas; a plot
   with no area is a labelled placeholder; a regional unit is not converted; a closed crop gets no
   growth stage; and no string in the payload claims a boundary survey, a sensor or satellite
   imagery the build does not have.
2. **Every block reads real rows.** Task counts, planner-linked tasks, expenses, produce lots,
   disease rows and soil tests all come from the same tables the API writes, so a change to a row
   changes the twin.
3. **Authorization is server-side and ownership-bound.** No grant gets 403, a foreign farm or crop
   id gets 404, and the read endpoints write nothing at all.
"""
import re
from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.utils import timezone
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import Role
from accounts.services import grant_role, revoke_role
from action_planner import services as planner
from action_planner.models import FarmAction
from calendar_tasks.models import FarmTask
from core.factories import auth_client, make_user
from crops.models import Crop
from disease_detection.models import Prediction
from farm_finance.models import Transaction
from farms.models import Farm
from farm_twin import services
from irrigation.models import IrrigationSchedule
from notifications.models import Notification
from soil.models import SoilTest
from weather.models import WeatherRecord


PROSE_FIELDS = {"label", "title", "detail", "note", "basis", "reason", "stage_note",
                "tile_note", "overallocation_note", "message", "what_we_show_instead",
                "how_to_get_it", "capability"}
CODE_LEAK = re.compile(r"[a-z]+__[a-z]+|SOIL_RANGES|Decimal\(|\.objects\.|None if ")


class TwinTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.today = timezone.localdate()
        self.user = make_user("twin_maya")
        self.other = make_user("twin_ravi")
        grant_role(self.user, Role.FARMER)
        grant_role(self.other, Role.FARMER)
        self.farm = Farm.objects.create(
            owner=self.user, name="River block", location="Gandhinagar", area=Decimal("4.0"),
            area_unit="acre", soil_type="loamy", irrigation_method="drip",
            latitude=Decimal("23.2"), longitude=Decimal("72.6"))
        self.other_farm = Farm.objects.create(
            owner=self.other, name="Ravi plot", location="Mehsana", area=Decimal("2.0"),
            area_unit="acre")

    # ------------------------------------------------------------------ factories

    def _crop(self, farm=None, name="Cotton", area="2.0", status=Crop.Status.ACTIVE,
              planted=40, harvest=30, **fields):
        return Crop.objects.create(
            farm=farm or self.farm, crop_name=name, variety="Bt", season="kharif", status=status,
            planted_date=self.today - timedelta(days=planted) if planted is not None else None,
            expected_harvest_date=self.today + timedelta(days=harvest) if harvest else None,
            area=Decimal(area) if area else None, area_unit="acre", **fields)

    def _soil(self, farm=None, days_ago=10, **overrides):
        values = {
            "ph": Decimal("6.9"), "nitrogen": Decimal("55"), "phosphorus": Decimal("17"),
            "potassium": Decimal("140"), "organic_carbon": Decimal("0.6"),
            "sulfur": Decimal("12"), "zinc": Decimal("0.6"), "iron": Decimal("4.1"),
            "ec": Decimal("1.1"),
        }
        values.update(overrides)
        return SoilTest.objects.create(farmer=self.user, farm=farm or self.farm,
                                       test_date=self.today - timedelta(days=days_ago), **values)

    def _twin(self, farm=None):
        return services.farm_twin(self.user, farm or self.farm)

    @staticmethod
    def _gap_sources(twin):
        return {gap["source"] for gap in twin["data_gaps"]}

    def _assert_clean_prose(self, node, path="$"):
        """Farmer-facing strings must read like sentences, not like the code behind them."""
        if isinstance(node, dict):
            for key, value in node.items():
                if isinstance(value, str) and key in PROSE_FIELDS:
                    self.assertIsNone(CODE_LEAK.search(value),
                                      f"code leaked into {path}.{key}: {value!r}")
                self._assert_clean_prose(value, f"{path}.{key}")
        elif isinstance(node, list):
            for index, value in enumerate(node):
                self._assert_clean_prose(value, f"{path}[{index}]")


class LayoutTests(TwinTestCase):
    def test_two_plots_split_the_canvas_by_recorded_area(self):
        self._crop(name="Big", area="3.0")
        self._crop(name="Small", area="1.0")
        twin = self._twin()
        tiles = {row["label"]: row for row in twin["plots"]}
        big, small = tiles["Big"], tiles["Small"]
        self.assertAlmostEqual(big["area_share"] + small["area_share"], 1.0, places=3)

        def area(row):
            return row["tile"]["w"] * row["tile"]["h"]

        # 3:1 recorded area, with the gutter between the tiles allowed to cost a little accuracy.
        self.assertAlmostEqual(area(big) / area(small), 3.0, delta=0.2)
        self.assertLess(area(big) + area(small), services.CANVAS_WIDTH * services.CANVAS_HEIGHT)
        self._assert_clean_prose(twin)

    def test_tiles_never_overlap(self):
        for index in range(4):
            self._crop(name=f"Plot {index}", area=str(index + 1))
        tiles = [row["tile"] for row in self._twin()["plots"]]
        for i, a in enumerate(tiles):
            for b in tiles[i + 1:]:
                separated = (a["x"] + a["w"] <= b["x"] + 0.01 or b["x"] + b["w"] <= a["x"] + 0.01
                             or a["y"] + a["h"] <= b["y"] + 0.01 or b["y"] + b["h"] <= a["y"] + 0.01)
                self.assertTrue(separated, f"overlap between {a} and {b}")

    def test_a_plot_without_an_area_is_a_labelled_placeholder(self):
        self._crop(name="Forgotten", area=None)
        self._crop(name="Measured", area="2.0")
        row = next(p for p in self._twin()["plots"] if p["label"] == "Forgotten")
        self.assertTrue(row["area_is_placeholder"])
        self.assertIsNone(row["area"])
        self.assertEqual(row["tile_note"], "Placeholder size - no area recorded for this crop")
        gap = [g for g in self._twin()["data_gaps"] if g["source"] == "plot_area"]
        self.assertEqual(len(gap), 1)
        self.assertIn("placeholder", gap[0]["detail"])

    def test_regional_units_are_not_converted(self):
        crop = self._crop(area="5.0")
        crop.area_unit = "bigha"
        crop.save(update_fields=["area_unit"])
        row = self._twin()["plots"][0]
        self.assertIsNone(row["area_hectares"])
        self.assertIsNone(row["weight_ha"])
        self.assertIn("regional unit", row["area_note"])
        self.assertTrue(row["area_is_placeholder"])

    def test_no_plots_reports_the_absence_instead_of_drawing_anything(self):
        twin = self._twin()
        self.assertEqual(twin["plots"], [])
        self.assertEqual(twin["totals"]["plot_count"], 0)
        self.assertIn("crops", self._gap_sources(twin))
        gap = next(g for g in twin["data_gaps"] if g["source"] == "crops")
        self.assertIn("no crop record", gap["detail"])
        self.assertEqual(gap["farm"], "River block")


class SourceRowTests(TwinTestCase):
    def test_task_counts_and_planner_origin_are_read_from_real_tasks(self):
        crop = self._crop()
        FarmTask.objects.create(farmer=self.user, farm=self.farm, crop=crop, title="Spray",
                                due_date=self.today - timedelta(days=2))
        row = self._twin()["plots"][0]
        self.assertEqual(row["tasks"], {"open": 1, "overdue": 1, "completed_recent": 0})
        upcoming = self._twin()["tasks"]["upcoming"]
        self.assertEqual(upcoming[0]["title"], "Spray")
        self.assertTrue(upcoming[0]["overdue"])
        self.assertFalse(upcoming[0]["from_planner"])

    def test_an_accepted_planner_action_shows_as_a_planner_task(self):
        crop = self._crop()
        plan = planner.generate(self.user, farm=self.farm, crop=crop)
        if not plan["actions"]:
            self.skipTest("no rule fired for this fixture")
        accepted = planner.accept(self.user, plan["actions"][0])
        row = next(p for p in self._twin()["tasks"]["upcoming"] if p["id"] == accepted.task_id)
        self.assertTrue(row["from_planner"])

    def test_irrigation_schedule_dates_are_reported_as_recorded(self):
        IrrigationSchedule.objects.create(
            farmer=self.user, farm=self.farm, method="drip", frequency_days=4,
            next_due_date=self.today + timedelta(days=2))
        schedule = self._twin()["irrigation"]["schedules"][0]
        self.assertEqual(schedule["due_in_days"], 2)
        self.assertEqual(schedule["method_label"], "Drip")

    def test_finance_block_totals_the_farmer_own_expenses(self):
        crop = self._crop()
        Transaction.objects.create(farmer=self.user, farm=self.farm, crop=crop, type="expense",
                                   category="fertilizer", amount=Decimal("1200.00"),
                                   date=self.today)
        detail = services.plot_detail(self.user, self.farm, crop)
        self.assertEqual(detail["plot"]["finance"]["expense_total"], 1200.0)
        self.assertEqual(detail["plot"]["finance"]["by_category"][0]["label"], "Fertilizer")
        self.assertIn("this plot", detail["plot"]["finance"]["scope"])

    def test_disease_rows_are_matched_by_the_crop_name_and_say_so(self):
        crop = self._crop(name="Cotton")
        Prediction.objects.create(farmer=self.user, crop_hint="cotton",
                                  disease_name="Leaf blight", status=Prediction.Status.OK,
                                  image="disease_images/cotton-leaf.jpg",
                                  confidence=Decimal("0.82"))
        detail = services.plot_detail(self.user, self.farm, crop)
        self.assertEqual(len(detail["plot"]["health"]["predictions"]), 1)
        self.assertIn("matched to this plot by the crop name", detail["plot"]["health"]["note"])

    def test_no_health_rows_means_no_health_flag(self):
        crop = self._crop(name="Groundnut")
        detail = services.plot_detail(self.user, self.farm, crop)
        self.assertEqual(detail["plot"]["health"]["predictions"], [])
        self.assertEqual(detail["plot"]["health"]["observations"], [])
        self.assertIn("rather than inventing one", detail["plot"]["health"]["note"])

    def test_soil_block_is_farm_level_and_says_it(self):
        self._crop()
        self._soil(days_ago=10)
        twin = self._twin()
        self.assertEqual(twin["soil"]["latest"]["age_days"], 10)
        self.assertFalse(twin["soil"]["plot_level_tests"])
        self.assertIn("stored against the farm", twin["soil"]["note"])

    def test_missing_soil_test_is_a_gap_not_a_zero(self):
        self._crop()
        WeatherRecord.objects.create(
            farm=self.farm, latitude=Decimal("23.2"), longitude=Decimal("72.6"),
            current={"temperature": 30}, daily=[], fetched_at=timezone.now())
        twin = self._twin()
        self.assertIsNone(twin["soil"]["latest"])
        self.assertEqual([g["source"] for g in twin["data_gaps"]], ["soil"])
        self.assertIn("No soil test", twin["soil"]["note"])


class WeatherAndStageTests(TwinTestCase):
    def test_a_stale_cache_is_reported_instead_of_drawn(self):
        self._crop()
        WeatherRecord.objects.create(
            farm=self.farm, latitude=Decimal("23.2"), longitude=Decimal("72.6"),
            current={"temperature": 30}, daily=[],
            fetched_at=timezone.now() - timedelta(hours=80))
        twin = self._twin()
        self.assertFalse(twin["weather"]["is_fresh"])
        self.assertEqual(twin["weather"]["current"], {})
        self.assertIn("No fresh forecast", twin["weather"]["note"])
        self.assertIn("weather", self._gap_sources(twin))

    def test_a_closed_crop_gets_no_growth_window(self):
        crop = self._crop(status=Crop.Status.HARVESTED, harvest=None)
        crop.harvested_date = self.today
        crop.save()
        row = self._twin()["plots"][0]
        self.assertIsNone(row["stage"])
        self.assertEqual(row["flag"], "harvested")
        self.assertIn("harvested", row["stage_note"])

    def test_a_crop_without_dates_is_unknown_not_establishment(self):
        self._crop(planted=None, harvest=None)
        row = self._twin()["plots"][0]
        self.assertEqual(row["flag"], "unknown")
        self.assertIn("No sowing or expected harvest date", row["stage_note"])
        self.assertIn("Dates not recorded", row["flag_label"])

    def test_past_harvest_window_is_labelled_as_past(self):
        self._crop(harvest=0)
        Crop.objects.filter(farm=self.farm).update(
            expected_harvest_date=self.today - timedelta(days=5))
        row = self._twin()["plots"][0]
        self.assertEqual(row["flag"], "past_window")
        self.assertEqual(row["flag_label"], "Past its own harvest date")


class LimitationTests(TwinTestCase):
    def test_limitations_are_always_present_and_name_the_missing_capabilities(self):
        capabilities = {item["capability"] for item in self._twin()["limitations"]}
        for wanted in ("Surveyed field boundaries", "Soil or moisture sensors on the map",
                       "Satellite or drone imagery"):
            self.assertIn(wanted, capabilities)
        for item in self._twin()["limitations"]:
            self.assertTrue(item["what_we_show_instead"], item)

    def test_the_layout_basis_says_sizes_come_from_recorded_areas(self):
        self._crop()
        basis = self._twin()["layout"]["basis"]
        self.assertIn("area you recorded", basis)
        self.assertIn("not geography", basis)

    def test_plot_area_above_the_farm_area_is_reported_not_hidden(self):
        self._crop(area="10.0")
        twin = self._twin()
        self.assertTrue(twin["totals"]["overallocation"])
        self.assertIn("needs correcting", twin["totals"]["overallocation_note"])

    def test_mixed_units_are_flagged_as_not_comparable(self):
        self._crop(area="2.0")
        crop = self._crop(name="Wheat", area="3.0")
        crop.area_unit = "hectare"
        crop.save(update_fields=["area_unit"])
        twin = self._twin()
        self.assertTrue(twin["totals"]["mixed_units"])
        self.assertEqual(sorted(twin["totals"]["units"]), ["acre", "hectare"])


class FarmIndexTests(TwinTestCase):
    def test_index_lists_only_this_account_s_farms(self):
        self._crop()
        self._crop(farm=self.other_farm, name="Ravi cotton")
        index = services.farm_index(self.user)
        self.assertEqual([f["name"] for f in index["farms"]], ["River block"])
        self.assertEqual(index["farms"][0]["plots"], 1)

    def test_no_farms_returns_an_empty_twin_with_a_notice(self):
        stranger = make_user("twin_stranger")
        grant_role(stranger, Role.FARMER)
        payload = services.farm_twin(stranger)
        self.assertIsNone(payload["farm"])
        self.assertEqual(payload["plots"], [])
        self.assertIn("owns no farm", payload["notice"])


class TwinApiTests(TwinTestCase):
    def setUp(self):
        super().setUp()
        self.crop = self._crop()

    def test_endpoints_need_authentication(self):
        anonymous = APIClient()
        for url in ("/api/v1/twin/", f"/api/v1/twin/farm/?farm={self.farm.pk}",
                    f"/api/v1/twin/plot/?farm={self.farm.pk}&crop={self.crop.pk}"):
            self.assertEqual(anonymous.get(url).status_code, 401, url)

    def test_a_non_farmer_gets_403(self):
        # Every account is born with the Farmer workspace (accounts.models post_save), so the
        # realistic negative is an account whose grant was withdrawn.
        plain = make_user("twin_plain")
        revoke_role(plain, Role.FARMER)
        client = auth_client(plain)
        response = client.get("/api/v1/twin/")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["error"]["code"], "workspace_not_granted")

    def test_a_foreign_farm_id_gets_404(self):
        client = auth_client(self.user)
        response = client.get(f"/api/v1/twin/farm/?farm={self.other_farm.pk}")
        self.assertEqual(response.status_code, 404)

    def test_a_foreign_crop_id_gets_404(self):
        other_crop = self._crop(farm=self.other_farm, name="Ravi cotton")
        client = auth_client(self.user)
        response = client.get(f"/api/v1/twin/plot/?farm={self.farm.pk}&crop={other_crop.pk}")
        self.assertEqual(response.status_code, 404)

    def test_plot_needs_both_ids(self):
        client = auth_client(self.user)
        self.assertEqual(client.get("/api/v1/twin/plot/").status_code, 400)
        response = client.get(f"/api/v1/twin/plot/?farm={self.farm.pk}")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "crop_required")

    def test_the_twin_writes_nothing(self):
        planner.generate(self.user, farm=self.farm, crop=self.crop)

        def snapshot():
            return (FarmTask.objects.count(), Crop.objects.count(), FarmAction.objects.count(),
                    Notification.objects.count(), WeatherRecord.objects.count(),
                    SoilTest.objects.count(), Transaction.objects.count())

        before = snapshot()
        client = auth_client(self.user)
        for url in ("/api/v1/twin/", f"/api/v1/twin/farm/?farm={self.farm.pk}",
                    f"/api/v1/twin/plot/?farm={self.farm.pk}&crop={self.crop.pk}"):
            self.assertEqual(client.get(url).status_code, 200, url)
        self.assertEqual(before, snapshot())

    def test_farm_payload_shape_and_farmer_facing_prose(self):
        client = auth_client(self.user)
        response = client.get(f"/api/v1/twin/farm/?farm={self.farm.pk}")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["success"])
        for key in ("farm", "totals", "layout", "plots", "weather", "soil", "irrigation",
                    "tasks", "finance", "history", "data_gaps", "record_completeness",
                    "limitations", "basis"):
            self.assertIn(key, payload)
        self._assert_clean_prose(payload)

    def test_plot_detail_carries_planner_actions(self):
        plan = planner.generate(self.user, farm=self.farm, crop=self.crop)
        client = auth_client(self.user)
        response = client.get(f"/api/v1/twin/plot/?farm={self.farm.pk}&crop={self.crop.pk}")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload["actions"]), len(plan["actions"]))
        if payload["actions"]:
            action = payload["actions"][0]
            for key in ("title", "reason", "priority", "method", "confidence", "data_as_of",
                        "cost_unavailable_reason", "suggested_date"):
                self.assertIn(key, action)

    def test_index_response_lists_owned_farms(self):
        client = auth_client(self.user)
        payload = client.get("/api/v1/twin/").json()
        self.assertTrue(payload["success"])
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["farms"][0]["name"], "River block")


class RevokedAccessTests(TwinTestCase):
    def test_revoking_the_farmer_grant_hides_the_twin(self):
        client = auth_client(self.user)
        self.assertEqual(client.get("/api/v1/twin/").status_code, 200)
        revoke_role(self.user, Role.FARMER)
        self.assertEqual(client.get("/api/v1/twin/").status_code, 403)
