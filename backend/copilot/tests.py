"""Copilot tests - the brief is assembled only from this farmer's own rows, never an LLM
call when no key is configured, an unowned farm is a 404 not a 403, and a farm with nothing
to report returns an honest empty state.

The provider is mocked everywhere so no test ever reaches the network. The `insurance` and
`offline` sibling apps are being built concurrently: their models may or may not exist yet,
so those sources are asserted to degrade to `unavailable` (never a crash, never another
farmer's data) rather than to a specific count.
"""
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.utils import timezone
from django.test import TestCase

from accounts.models import Role
from accounts.services import grant_role, revoke_role
from ai_engine.assistant import provider
from calendar_tasks.models import FarmTask
from copilot import services
from copilot.models import CopilotBrief
from core.factories import auth_client, make_user
from crops.models import Crop
from farm_finance.models import Transaction
from farms.models import Farm
from field_operations.models import FollowUpTask
from irrigation.models import IrrigationSchedule
from marketplace.models import ProduceListing
from notifications.models import Notification
from orders.models import Order
from weather.models import WeatherAlert


class CopilotTestCase(TestCase):
    """Shared fixtures; the AI provider is forced OFF so every default brief is rule-built."""

    def setUp(self):
        # DRF throttling keeps its counters in the cache, and the shared cache is not rolled
        # back between tests, so a whole-suite run can exhaust the login rate from one address.
        cache.clear()
        self.today = timezone.localdate()
        self.user = make_user("grower_maya")
        self.other = make_user("grower_ravi")
        self.farm = self._farm(self.user, "North field")
        self.other_farm = self._farm(self.other, "Ravi plot")
        # No AI key in any brief test unless the test opts in explicitly.
        patcher = patch.object(provider, "is_configured", return_value=False)
        patcher.start()
        self.addCleanup(patcher.stop)

    # ----------------------------------------------------------- model factories

    def _farm(self, owner, name):
        return Farm.objects.create(
            owner=owner, name=name, location="Somewhere", area=Decimal("2.0"),
            area_unit="acre", soil_type="loamy", irrigation_method="drip")

    def _task(self, farmer, farm, title, days=1, status=FarmTask.Status.PENDING,
              priority=FarmTask.Priority.MEDIUM):
        return FarmTask.objects.create(
            farmer=farmer, farm=farm, title=title, due_date=self.today - timedelta(days=days),
            status=status, priority=priority, task_type=FarmTask.TaskType.IRRIGATION)

    def _alert(self, farmer, farm, severity="high", is_read=False, message="Heavy rain likely"):
        return WeatherAlert.objects.create(
            farmer=farmer, farm=farm, alert_type="heavy_rain", severity=severity,
            message=message, is_read=is_read, date_bucket=self.today)

    def _irrigation(self, farmer, farm, days=0, active=True):
        return IrrigationSchedule.objects.create(
            farmer=farmer, farm=farm, method="drip", frequency_days=3,
            next_due_date=self.today + timedelta(days=days), active=active)

    def _crop(self, farm, name, days=0, status=Crop.Status.ACTIVE):
        return Crop.objects.create(
            farm=farm, crop_name=name, season=Crop.Season.KHARIF, status=status,
            expected_harvest_date=self.today + timedelta(days=days))

    def _listing(self, seller, farm, crop="Wheat"):
        return ProduceListing.objects.create(
            seller=seller, farm=farm, crop_name=crop, quantity=Decimal("10"), unit="quintal",
            price_per_unit=Decimal("1500"), location="Market", state="MH",
            status=ProduceListing.Status.AVAILABLE)

    def _order(self, seller, buyer, listing, status=Order.Status.PENDING):
        return Order.objects.create(
            listing=listing, buyer=buyer, seller=seller, quantity=Decimal("5"),
            agreed_unit_price=Decimal("1500"), total=Decimal("7500"), status=status)

    def _follow(self, farmer, farm, title, days=1, status=FollowUpTask.Status.OPEN):
        return FollowUpTask.objects.create(
            farmer=farmer, farm=farm, title=title, due_date=self.today - timedelta(days=days),
            status=status, assigned_to=farmer)

    def _client(self, user=None):
        return auth_client(user or self.user)


# ============================================================================= brief basics

class BriefShapeTests(CopilotTestCase):
    def test_unconfigured_brief_is_rules_mode(self):
        brief = services.build_brief(self.user)
        self.assertEqual(brief["mode"], "rules")

    def test_unconfigured_brief_has_no_narrative(self):
        brief = services.build_brief(self.user)
        self.assertIsNone(brief["narrative"])

    def test_unconfigured_brief_carries_reason(self):
        brief = services.build_brief(self.user)
        self.assertEqual(brief["reason"], services.NO_KEY_REASON)

    def test_brief_has_documented_top_level_keys(self):
        brief = services.build_brief(self.user)
        for key in ("generated_at", "date", "farm", "mode", "headline", "priority_order",
                    "sections", "items", "metrics", "sources", "is_empty", "total_actions"):
            self.assertIn(key, brief)

    def test_priority_order_matches_rules(self):
        brief = services.build_brief(self.user)
        self.assertEqual(brief["priority_order"], services.PRIORITY_KEYS)

    def test_priority_order_is_documented_sequence(self):
        self.assertEqual(
            services.PRIORITY_KEYS,
            ["weather-alert", "overdue-task", "irrigation-due", "harvest-window",
             "offline-changes", "insurance-action", "marketplace-order", "open-follow-up",
             "all-clear"])

    def test_metrics_present_with_keys(self):
        brief = services.build_brief(self.user)
        keys = {m["key"] for m in brief["metrics"]}
        self.assertIn("farms", keys)
        self.assertIn("active_crops", keys)
        self.assertTrue(all({"key", "label", "value", "source"} <= set(m) for m in brief["metrics"]))

    def test_sources_lists_all_allowed_sources(self):
        brief = services.build_brief(self.user)
        names = {s["source"] for s in brief["sources"]}
        self.assertEqual(names, {s["source"] for s in services.SOURCES})
        self.assertEqual(len(brief["sources"]), 12)

    def test_build_brief_writes_nothing(self):
        before = CopilotBrief.objects.count()
        self._task(self.user, self.farm, "Spray aphids")
        services.build_brief(self.user)
        self.assertEqual(CopilotBrief.objects.count(), before)


# ============================================================================ empty state

class EmptyStateTests(CopilotTestCase):
    def test_farmer_with_no_data_is_empty(self):
        fresh = make_user("just_signed_up")
        brief = services.build_brief(fresh)
        self.assertTrue(brief["is_empty"])

    def test_empty_state_single_all_clear_section(self):
        fresh = make_user("bare_farmer")
        brief = services.build_brief(fresh)
        self.assertEqual(len(brief["sections"]), 1)
        self.assertEqual(brief["sections"][0]["key"], "all-clear")

    def test_empty_headline_is_honest(self):
        fresh = make_user("quiet_farmer")
        brief = services.build_brief(fresh)
        self.assertIn("Nothing needs your attention", brief["headline"])

    def test_empty_brief_total_actions_zero(self):
        fresh = make_user("idle_farmer")
        brief = services.build_brief(fresh)
        self.assertEqual(brief["total_actions"], 0)

    def test_no_farms_yet_still_returns_empty_not_error(self):
        # The farmer exists but has recorded nothing: an honest empty, never filler.
        brief = services.build_brief(self.user)
        self.assertTrue(brief["is_empty"])
        self.assertEqual(brief["sections"][0]["items"][0]["id"], None)


# ==================================================================== buckets & ordering

class BucketPopulationTests(CopilotTestCase):
    def test_high_unread_alert_populates_weather_section(self):
        self._alert(self.user, self.farm, severity="high")
        brief = services.build_brief(self.user)
        keys = [s["key"] for s in brief["sections"]]
        self.assertIn("weather-alert", keys)

    def test_overdue_task_populates_section(self):
        self._task(self.user, self.farm, "Fix the bund")
        brief = services.build_brief(self.user)
        self.assertIn("overdue-task", [s["key"] for s in brief["sections"]])

    def test_irrigation_due_today_populates_section(self):
        self._irrigation(self.user, self.farm, days=0)
        brief = services.build_brief(self.user)
        self.assertIn("irrigation-due", [s["key"] for s in brief["sections"]])

    def test_harvest_window_open_populates_section(self):
        self._crop(self.farm, "Tomato", days=0)
        brief = services.build_brief(self.user)
        self.assertIn("harvest-window", [s["key"] for s in brief["sections"]])

    def test_pending_order_populates_section(self):
        listing = self._listing(self.user, self.farm)
        self._order(self.user, self.other, listing)
        brief = services.build_brief(self.user)
        self.assertIn("marketplace-order", [s["key"] for s in brief["sections"]])

    def test_open_follow_up_populates_section(self):
        self._follow(self.user, self.farm, "Bring a soil sample")
        brief = services.build_brief(self.user)
        self.assertIn("open-follow-up", [s["key"] for s in brief["sections"]])

    def test_sections_follow_documented_priority_order(self):
        self._task(self.user, self.farm, "Overdue task")
        self._alert(self.user, self.farm, severity="high")
        self._irrigation(self.user, self.farm, days=0)
        brief = services.build_brief(self.user)
        priorities = [s["priority"] for s in brief["sections"]]
        self.assertEqual(priorities, sorted(priorities))
        self.assertEqual(brief["sections"][0]["key"], "weather-alert")
        self.assertEqual(brief["sections"][1]["key"], "overdue-task")

    def test_read_alert_not_counted(self):
        self._alert(self.user, self.farm, severity="high", is_read=True)
        brief = services.build_brief(self.user)
        self.assertNotIn("weather-alert", [s["key"] for s in brief["sections"]])

    def test_low_severity_alert_not_counted(self):
        self._alert(self.user, self.farm, severity="low")
        brief = services.build_brief(self.user)
        self.assertNotIn("weather-alert", [s["key"] for s in brief["sections"]])

    def test_medium_alert_not_in_high_bucket(self):
        self._alert(self.user, self.farm, severity="medium")
        brief = services.build_brief(self.user)
        self.assertNotIn("weather-alert", [s["key"] for s in brief["sections"]])

    def test_completed_task_not_overdue(self):
        self._task(self.user, self.farm, "Done already", status=FarmTask.Status.COMPLETED)
        brief = services.build_brief(self.user)
        self.assertNotIn("overdue-task", [s["key"] for s in brief["sections"]])

    def test_task_due_today_not_in_overdue_bucket(self):
        self._task(self.user, self.farm, "Due today", days=0)
        brief = services.build_brief(self.user)
        self.assertNotIn("overdue-task", [s["key"] for s in brief["sections"]])

    def test_future_harvest_not_in_window(self):
        self._crop(self.farm, "Chilli", days=10)
        brief = services.build_brief(self.user)
        self.assertNotIn("harvest-window", [s["key"] for s in brief["sections"]])

    def test_accepted_order_not_pending_bucket(self):
        listing = self._listing(self.user, self.farm)
        self._order(self.user, self.other, listing, status=Order.Status.ACCEPTED)
        brief = services.build_brief(self.user)
        self.assertNotIn("marketplace-order", [s["key"] for s in brief["sections"]])

    def test_done_follow_up_not_open_bucket(self):
        self._follow(self.user, self.farm, "Finished follow-up", status=FollowUpTask.Status.DONE)
        brief = services.build_brief(self.user)
        self.assertNotIn("open-follow-up", [s["key"] for s in brief["sections"]])

    def test_inactive_irrigation_not_counted(self):
        self._irrigation(self.user, self.farm, days=0, active=False)
        brief = services.build_brief(self.user)
        self.assertNotIn("irrigation-due", [s["key"] for s in brief["sections"]])

    def test_harvested_crop_not_in_window(self):
        self._crop(self.farm, "Onion", days=0, status=Crop.Status.HARVESTED)
        brief = services.build_brief(self.user)
        self.assertNotIn("harvest-window", [s["key"] for s in brief["sections"]])

    def test_total_actions_is_sum_of_buckets(self):
        self._task(self.user, self.farm, "T1")
        self._task(self.user, self.farm, "T2")
        self._alert(self.user, self.farm, severity="high")
        brief = services.build_brief(self.user)
        self.assertEqual(brief["total_actions"], 3)

    def test_headline_mentions_total(self):
        self._task(self.user, self.farm, "Only overdue")
        brief = services.build_brief(self.user)
        self.assertIn("1 thing need you today", brief["headline"])

    def test_every_item_carries_source_and_link(self):
        self._task(self.user, self.farm, "Spray")
        self._crop(self.farm, "Wheat", days=0)
        brief = services.build_brief(self.user)
        self.assertTrue(brief["items"])
        for item in brief["items"]:
            self.assertIn("source", item)
            self.assertTrue(item["link"].startswith("/"))

    def test_section_count_matches_items(self):
        self._task(self.user, self.farm, "A")
        self._task(self.user, self.farm, "B")
        brief = services.build_brief(self.user)
        section = next(s for s in brief["sections"] if s["key"] == "overdue-task")
        self.assertEqual(section["count"], 2)
        self.assertEqual(len(section["items"]), 2)

    def test_all_clear_suppressed_when_work_exists(self):
        self._task(self.user, self.farm, "Busy")
        brief = services.build_brief(self.user)
        self.assertNotIn("all-clear", [s["key"] for s in brief["sections"]])


# =========================================================================== farm scoping

class FarmScopeTests(CopilotTestCase):
    def test_farm_filter_excludes_other_farm_rows(self):
        second = self._farm(self.user, "South field")
        self._task(self.user, second, "South only")
        self._alert(self.user, second, severity="high")
        brief = services.build_brief(self.user, farm=self.farm)
        keys = [s["key"] for s in brief["sections"]]
        self.assertNotIn("overdue-task", keys)
        self.assertNotIn("weather-alert", keys)

    def test_farm_filter_keeps_own_farm_rows(self):
        self._task(self.user, self.farm, "North only")
        brief = services.build_brief(self.user, farm=self.farm)
        self.assertIn("overdue-task", [s["key"] for s in brief["sections"]])

    def test_farm_scope_reflected_in_farm_name(self):
        brief = services.build_brief(self.user, farm=self.farm)
        self.assertEqual(brief["farm"], self.farm.pk)
        self.assertEqual(brief["farm_name"], "North field")

    def test_no_farm_scope_is_all_farms(self):
        brief = services.build_brief(self.user)
        self.assertIsNone(brief["farm"])
        self.assertEqual(brief["scope"], "all your farms")

    def test_unowned_farm_resolves_to_not_found(self):
        farm, error = services.resolve_farm(self.user, self.other_farm.pk)
        self.assertIsNone(farm)
        self.assertEqual(error[0], "not_found")

    def test_non_digit_farm_is_not_found(self):
        farm, error = services.resolve_farm(self.user, "abc")
        self.assertIsNone(farm)
        self.assertEqual(error[0], "not_found")

    def test_owned_farm_resolves(self):
        farm, error = services.resolve_farm(self.user, self.farm.pk)
        self.assertEqual(farm, self.farm)
        self.assertIsNone(error)


# ==================================================================== cross-tenant leak

class CrossTenantTests(CopilotTestCase):
    def test_other_farmers_task_not_in_brief(self):
        self._task(self.other, self.other_farm, "Ravi's job")
        brief = services.build_brief(self.user)
        self.assertTrue(brief["is_empty"])

    def test_other_farmers_alert_not_in_brief(self):
        self._alert(self.other, self.other_farm, severity="high")
        brief = services.build_brief(self.user)
        self.assertNotIn("weather-alert", [s["key"] for s in brief["sections"]])

    def test_other_farmers_crop_not_in_brief(self):
        self._crop(self.other_farm, "Ravi rice", days=0)
        brief = services.build_brief(self.user)
        self.assertNotIn("harvest-window", [s["key"] for s in brief["sections"]])

    def test_other_farmers_order_not_in_brief(self):
        listing = self._listing(self.other, self.other_farm)
        self._order(self.other, self.user, listing)
        brief = services.build_brief(self.user)
        self.assertNotIn("marketplace-order", [s["key"] for s in brief["sections"]])

    def test_other_farmers_follow_up_not_in_brief(self):
        self._follow(self.other, self.other_farm, "Ravi follow-up")
        brief = services.build_brief(self.user)
        self.assertNotIn("open-follow-up", [s["key"] for s in brief["sections"]])

    def test_farms_metric_counts_only_mine(self):
        brief = services.build_brief(self.user)
        farms_metric = next(m for m in brief["metrics"] if m["key"] == "farms")
        self.assertEqual(farms_metric["value"], 1)

    def test_sources_notifications_counts_only_mine(self):
        Notification.objects.create(user=self.other, title="Ravi note")
        rows = services._source_transparency(self.user, None)
        notif = next(r for r in rows if r["source"] == "notifications")
        self.assertEqual(notif["count"], 0)

    def test_sources_ledger_counts_only_mine(self):
        Transaction.objects.create(farmer=self.other, type="expense", category="seed",
                                   amount=Decimal("100"), date=self.today)
        rows = services._source_transparency(self.user, None)
        finance = next(r for r in rows if r["source"] == "farm_finance")
        self.assertEqual(finance["count"], 0)


# =========================================================================== HTTP: brief

class BriefEndpointTests(CopilotTestCase):
    def test_get_brief_returns_rules_mode(self):
        res = self._client().get("/api/v1/copilot/brief/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["success"])
        self.assertEqual(res.data["mode"], "rules")
        self.assertIsNone(res.data["narrative"])
        self.assertEqual(res.data["reason"], services.NO_KEY_REASON)

    def test_get_brief_no_llm_when_unconfigured(self):
        with patch.object(provider, "chat") as chat_mock:
            res = self._client().get("/api/v1/copilot/brief/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["mode"], "rules")
        chat_mock.assert_not_called()

    def test_get_brief_with_data_returns_sections(self):
        self._task(self.user, self.farm, "Deadline work")
        res = self._client().get("/api/v1/copilot/brief/")
        keys = [s["key"] for s in res.data["sections"]]
        self.assertIn("overdue-task", keys)

    def test_brief_unowned_farm_is_404(self):
        res = self._client().get(f"/api/v1/copilot/brief/?farm={self.other_farm.pk}")
        self.assertEqual(res.status_code, 404, res.data)

    def test_brief_unknown_farm_is_404_not_403(self):
        res = self._client().get("/api/v1/copilot/brief/?farm=999999")
        self.assertEqual(res.status_code, 404, res.data)

    def test_brief_non_digit_farm_is_404(self):
        res = self._client().get("/api/v1/copilot/brief/?farm=abc")
        self.assertEqual(res.status_code, 404, res.data)

    def test_brief_owned_farm_ok(self):
        res = self._client().get(f"/api/v1/copilot/brief/?farm={self.farm.pk}")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["farm_name"], "North field")

    def test_brief_invalid_date_is_400(self):
        res = self._client().get("/api/v1/copilot/brief/?date=not-a-date")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertEqual(res.data["error"]["code"], "invalid_date")

    def test_brief_valid_date_ok(self):
        res = self._client().get(f"/api/v1/copilot/brief/?date={self.today.isoformat()}")
        self.assertEqual(res.status_code, 200, res.data)


# ==================================================================== HTTP: workspace gate

class WorkspaceEnforcementTests(CopilotTestCase):
    def setUp(self):
        super().setUp()
        self.buyer = make_user("pure_buyer")
        revoke_role(self.buyer, Role.FARMER)
        grant_role(self.buyer, Role.BUYER)

    def _buyer_client(self):
        return auth_client(self.buyer)

    def test_non_farmer_get_brief_403(self):
        res = self._buyer_client().get("/api/v1/copilot/brief/")
        self.assertEqual(res.status_code, 403, res.data)

    def test_non_farmer_workspace_error_code(self):
        res = self._buyer_client().get("/api/v1/copilot/brief/")
        self.assertEqual(res.data["error"]["code"], "workspace_not_granted")

    def test_non_farmer_post_briefs_403(self):
        res = self._buyer_client().post("/api/v1/copilot/briefs/", {}, format="json")
        self.assertEqual(res.status_code, 403, res.data)

    def test_non_farmer_checklist_403(self):
        res = self._buyer_client().get("/api/v1/copilot/checklist/")
        self.assertEqual(res.status_code, 403, res.data)

    def test_non_farmer_sources_403(self):
        res = self._buyer_client().get("/api/v1/copilot/sources/")
        self.assertEqual(res.status_code, 403, res.data)

    def test_farmer_get_brief_allowed(self):
        res = self._client().get("/api/v1/copilot/brief/")
        self.assertEqual(res.status_code, 200, res.data)

    def test_unauthenticated_brief_rejected(self):
        from rest_framework.test import APIClient
        res = APIClient().get("/api/v1/copilot/brief/")
        self.assertIn(res.status_code, (401, 403))


# =================================================================== saved briefs

class SavedBriefTests(CopilotTestCase):
    def test_post_brief_creates_snapshot(self):
        res = self._client().post("/api/v1/copilot/briefs/", {}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["mode"], "rules")

    def test_saved_snapshot_persists(self):
        self._client().post("/api/v1/copilot/briefs/", {}, format="json")
        self.assertEqual(CopilotBrief.objects.filter(farmer=self.user).count(), 1)

    def test_saved_sections_match_live(self):
        self._task(self.user, self.farm, "Persist me")
        res = self._client().post("/api/v1/copilot/briefs/", {}, format="json")
        section_keys = [s["key"] for s in res.data["sections"]]
        self.assertIn("overdue-task", section_keys)

    def test_saved_source_counts_stored(self):
        self._client().post("/api/v1/copilot/briefs/", {}, format="json")
        brief = CopilotBrief.objects.get(farmer=self.user)
        self.assertIn("insurance", brief.source_counts)
        self.assertIn("offline", brief.source_counts)

    def test_list_briefs_shows_own(self):
        self._client().post("/api/v1/copilot/briefs/", {}, format="json")
        res = self._client().get("/api/v1/copilot/briefs/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["count"], 1)

    def test_list_briefs_excludes_other_farmer(self):
        other_client = auth_client(self.other)
        other_client.post("/api/v1/copilot/briefs/", {}, format="json")
        res = self._client().get("/api/v1/copilot/briefs/")
        self.assertEqual(res.data["count"], 0)

    def test_delete_own_brief(self):
        created = self._client().post("/api/v1/copilot/briefs/", {}, format="json")
        pk = created.data["id"]
        res = self._client().delete(f"/api/v1/copilot/briefs/{pk}/")
        self.assertEqual(res.status_code, 204, res.data)
        self.assertFalse(CopilotBrief.objects.filter(pk=pk).exists())

    def test_delete_other_farmer_brief_is_404(self):
        created = auth_client(self.other).post("/api/v1/copilot/briefs/", {}, format="json")
        pk = created.data["id"]
        res = self._client().delete(f"/api/v1/copilot/briefs/{pk}/")
        self.assertEqual(res.status_code, 404, res.data)
        self.assertTrue(CopilotBrief.objects.filter(pk=pk).exists())

    def test_delete_unknown_brief_is_404(self):
        res = self._client().delete("/api/v1/copilot/briefs/999999/")
        self.assertEqual(res.status_code, 404, res.data)

    def test_can_delete_true_for_owner(self):
        created = self._client().post("/api/v1/copilot/briefs/", {}, format="json")
        res = self._client().get(f"/api/v1/copilot/briefs/{created.data['id']}/")
        self.assertTrue(res.data["can_delete"])

    def test_saved_brief_with_farm_stores_name(self):
        res = self._client().post("/api/v1/copilot/briefs/", {"farm": self.farm.pk}, format="json")
        self.assertEqual(res.data["farm_name"], "North field")

    def test_saved_brief_section_count_field(self):
        self._task(self.user, self.farm, "Counted")
        res = self._client().post("/api/v1/copilot/briefs/", {}, format="json")
        self.assertEqual(res.data["section_count"], len(res.data["sections"]))

    def test_save_brief_with_unowned_farm_is_404(self):
        res = self._client().post("/api/v1/copilot/briefs/",
                                  {"farm": self.other_farm.pk}, format="json")
        self.assertEqual(res.status_code, 404, res.data)


# ============================================================================ narrative

class NarrativeProviderTests(CopilotTestCase):
    def test_configured_provider_gives_ai_mode(self):
        with patch.object(provider, "is_configured", return_value=True), \
             patch.object(provider, "chat", return_value="Rain tomorrow; harvest the tomatoes.") as chat:
            self._crop(self.farm, "Tomato", days=0)
            brief = services.build_brief(self.user)
        self.assertEqual(brief["mode"], "ai")
        self.assertEqual(brief["narrative"], "Rain tomorrow; harvest the tomatoes.")
        chat.assert_called_once()

    def test_configured_provider_sets_model_label(self):
        with patch.object(provider, "is_configured", return_value=True), \
             patch.object(provider, "chat", return_value="ok"):
            brief = services.build_brief(self.user)
        self.assertTrue(brief["model_label"])

    def test_provider_failure_falls_back_to_rules(self):
        with patch.object(provider, "is_configured", return_value=True), \
             patch.object(provider, "chat",
                          side_effect=provider.AssistantProviderError("upstream 503")):
            brief = services.build_brief(self.user)
        self.assertEqual(brief["mode"], "rules")
        self.assertIsNone(brief["narrative"])
        self.assertIn("provider", brief["reason"])

    def test_narrative_never_fabricates_beyond_rules(self):
        # With rules off and a mocked narrative the sections are still computed first.
        with patch.object(provider, "is_configured", return_value=True), \
             patch.object(provider, "chat", return_value="summary"):
            self._task(self.user, self.farm, "Task")
            brief = services.build_brief(self.user)
        self.assertIn("overdue-task", [s["key"] for s in brief["sections"]])

    def test_save_brief_stores_ai_mode_when_configured(self):
        with patch.object(provider, "is_configured", return_value=True), \
             patch.object(provider, "chat", return_value="Saved narrative"):
            res = self._client().post("/api/v1/copilot/briefs/", {}, format="json")
        self.assertEqual(res.data["mode"], "ai")
        self.assertEqual(res.data["model_label"], provider.get_model())

    def test_chat_not_called_when_unconfigured_via_save(self):
        with patch.object(provider, "chat") as chat:
            self._client().post("/api/v1/copilot/briefs/", {}, format="json")
        chat.assert_not_called()


# ==================================================================== optional sources

class OptionalSourceDegradationTests(CopilotTestCase):
    def test_offline_source_status_is_valid(self):
        rows = services._source_transparency(self.user, None)
        offline = next(r for r in rows if r["source"] == "offline")
        self.assertIn(offline["status"], ("available", "unavailable"))

    def test_insurance_source_status_is_valid(self):
        rows = services._source_transparency(self.user, None)
        insurance = next(r for r in rows if r["source"] == "insurance")
        self.assertIn(insurance["status"], ("available", "unavailable"))

    def test_unavailable_source_has_reason_and_null_count(self):
        rows = services._source_transparency(self.user, None)
        for row in rows:
            if row["status"] == "unavailable":
                self.assertIsNone(row["count"])
                self.assertTrue(row["reason"])

    def test_available_source_has_integer_count(self):
        rows = services._source_transparency(self.user, None)
        for row in rows:
            if row["status"] == "available":
                self.assertIsInstance(row["count"], int)

    def test_offline_bucket_key_present_in_priority_order(self):
        brief = services.build_brief(self.user)
        # offline-changes is always a documented priority key even when its rows are absent.
        self.assertIn("offline-changes", brief["priority_order"])
        self.assertIn("insurance-action", brief["priority_order"])

    def test_optional_buckets_never_break_the_brief(self):
        self._task(self.user, self.farm, "Some work")
        brief = services.build_brief(self.user)  # insurance/offline may be unavailable
        self.assertTrue(any(s["key"] == "overdue-task" for s in brief["sections"]))

    def test_pending_changes_count_is_int_or_none(self):
        value = services.pending_changes_count(self.user)
        self.assertTrue(value is None or isinstance(value, int))


# ============================================================================ checklist

class ChecklistTests(CopilotTestCase):
    def test_checklist_includes_due_task(self):
        self._task(self.user, self.farm, "Do now")
        data = services.build_checklist(self.user)
        self.assertTrue(any(t["title"] == "Do now" for t in data["tasks"]))

    def test_checklist_includes_task_due_today(self):
        self._task(self.user, self.farm, "Today only", days=0)
        data = services.build_checklist(self.user)
        self.assertEqual(data["counts"]["tasks_due"], 1)

    def test_checklist_excludes_completed(self):
        self._task(self.user, self.farm, "Finished", status=FarmTask.Status.COMPLETED)
        data = services.build_checklist(self.user)
        self.assertEqual(data["counts"]["tasks_due"], 0)

    def test_checklist_includes_irrigation_today(self):
        self._irrigation(self.user, self.farm, days=0)
        data = services.build_checklist(self.user)
        self.assertEqual(data["counts"]["irrigation_today"], 1)

    def test_checklist_includes_high_alert(self):
        self._alert(self.user, self.farm, severity="high")
        data = services.build_checklist(self.user)
        self.assertEqual(data["counts"]["high_alerts"], 1)

    def test_checklist_excludes_medium_alert(self):
        self._alert(self.user, self.farm, severity="medium")
        data = services.build_checklist(self.user)
        self.assertEqual(data["counts"]["high_alerts"], 0)

    def test_checklist_empty_farmer_is_empty(self):
        fresh = make_user("nothing_to_do")
        data = services.build_checklist(fresh)
        self.assertTrue(data["is_empty"])

    def test_checklist_farm_scoped(self):
        second = self._farm(self.user, "East field")
        self._task(self.user, second, "East job")
        data = services.build_checklist(self.user, farm=self.farm)
        self.assertEqual(data["counts"]["tasks_due"], 0)

    def test_checklist_other_farmer_task_absent(self):
        self._task(self.other, self.other_farm, "Ravi task")
        data = services.build_checklist(self.user)
        self.assertEqual(data["counts"]["tasks_due"], 0)

    def test_checklist_endpoint_ok(self):
        self._task(self.user, self.farm, "Endpoint task")
        res = self._client().get("/api/v1/copilot/checklist/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["success"])

    def test_checklist_unowned_farm_is_404(self):
        res = self._client().get(f"/api/v1/copilot/checklist/?farm={self.other_farm.pk}")
        self.assertEqual(res.status_code, 404, res.data)


# ============================================================================ sources ep

class SourcesEndpointTests(CopilotTestCase):
    def test_sources_endpoint_ok(self):
        res = self._client().get("/api/v1/copilot/sources/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(len(res.data["sources"]), 12)

    def test_sources_never_reads_community(self):
        res = self._client().get("/api/v1/copilot/sources/")
        self.assertIn("community", res.data["never_reads"])

    def test_sources_read_scope_farmer_only(self):
        res = self._client().get("/api/v1/copilot/sources/")
        self.assertIn("farmer", res.data["read_scope"].lower())

    def test_sources_counts_are_int_or_none(self):
        res = self._client().get("/api/v1/copilot/sources/")
        for row in res.data["sources"]:
            self.assertTrue(row["count"] is None or isinstance(row["count"], int))

    def test_sources_farms_count_only_mine(self):
        res = self._client().get("/api/v1/copilot/sources/")
        farms = next(r for r in res.data["sources"] if r["source"] == "farms")
        self.assertEqual(farms["count"], 1)

    def test_sources_endpoint_farm_scoped_ok(self):
        res = self._client().get(f"/api/v1/copilot/sources/?farm={self.farm.pk}")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["farm"], self.farm.pk)
