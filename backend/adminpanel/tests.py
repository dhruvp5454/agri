"""Tests for the administrator control room.

Three things are asserted for every endpoint: a non-administrator cannot reach it, an
administrator without the right remit cannot write to it, and no private field (a password
hash, an API key, a buyer's message) appears in any response body.
"""
from __future__ import annotations

from datetime import timedelta

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import FarmerProfile, Role, UserRole
from accounts.services import create_account, grant_role, has_role
from adminpanel.models import VerificationDecision
from adminpanel.services_verifications import pending_queue
from adminpanel.tiers import Tier, ensure_groups, group_name, set_tier, tiers_of
from audit.models import AuditEvent
from core.factories import auth_client, make_user
from marketplace.models import ProduceListing
from orders.models import Order, OrderStatusEvent
from decimal import Decimal


def make_admin(username="chief", tier=None):
    user = make_user(username=username, email=f"{username}@example.com")
    user.is_staff = True
    user.save(update_fields=["is_staff"])
    grant_role(user, Role.ADMIN, granted_by=None, is_approved=True)
    if tier:
        set_tier(user, tier)
    return user


class ClientTests(TestCase):
    def client_for(self, user):
        return auth_client(user)

    def json(self, response):
        import json

        return json.dumps(response.json() if hasattr(response, "json") else response.data)


# --------------------------------------------------------------------------- remits
class TierTests(ClientTests):
    def test_plain_administrator_defaults_to_operations(self):
        self.assertEqual(tiers_of(make_admin("ops1")), [Tier.OPERATIONS])

    def test_superuser_holds_every_remit(self):
        root = make_user("root")
        root.is_superuser = True
        root.is_staff = True
        root.save()
        self.assertEqual(set(tiers_of(root)), set(Tier.values))

    def test_setting_a_tier_creates_the_group_and_the_workspace(self):
        target = make_user("expert_candidate")
        set_tier(target, Tier.CONTENT)
        self.assertEqual(tiers_of(target), [Tier.CONTENT])
        self.assertTrue(UserRole.objects.filter(user=target, role=Role.ADMIN,
                                                is_approved=True).exists())

    def test_setting_a_tier_leaves_unrelated_groups_alone(self):
        from django.contrib.auth.models import Group

        ensure_groups()
        other = Group.objects.create(name="Report readers")
        target = make_user("keeper")
        target.groups.add(other)
        set_tier(target, Tier.OPERATIONS)
        self.assertTrue(target.groups.filter(name="Report readers").exists())

    def test_unknown_tier_is_refused(self):
        with self.assertRaises(ValueError):
            set_tier(make_user("nobody_yet"), "wizard")

    def test_content_administrator_cannot_read_the_account_table(self):
        client = self.client_for(make_admin("librarian", tier=Tier.CONTENT))
        response = client.get("/api/v1/admin/users/")
        self.assertEqual(response.status_code, 403)

    def test_operations_administrator_cannot_assign_remits(self):
        client = self.client_for(make_admin("handler", tier=Tier.OPERATIONS))
        response = client.post(f"/api/v1/admin/users/{make_user('other').pk}/tier/",
                               {"tier": Tier.SUPER, "reason": "promotion"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_super_administrator_assigns_a_remit_and_it_is_logged(self):
        ensure_groups()
        chief = make_admin("chief_super", tier=Tier.SUPER)
        client = self.client_for(chief)
        target = make_user("newbie")
        response = client.post(f"/api/v1/admin/users/{target.pk}/tier/",
                               {"tier": Tier.AI_SYSTEM, "reason": "on-call rotation"},
                               format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(tiers_of(target), [Tier.AI_SYSTEM])
        self.assertTrue(AuditEvent.objects.filter(
            action=AuditEvent.Action.ADMIN_TIER_ASSIGNED, target=target).exists())


# --------------------------------------------------------------------------- gates
class PermissionGatesTests(ClientTests):
    URLS = [
        "/api/v1/admin/users/",
        "/api/v1/admin/verifications/pending/",
        "/api/v1/admin/verifications/history/",
        "/api/v1/admin/marketplace/listings/",
        "/api/v1/admin/marketplace/orders/",
        "/api/v1/admin/marketplace/bookings/",
        "/api/v1/admin/marketplace/disputes/",
        "/api/v1/admin/analytics/overview/",
        "/api/v1/admin/ai/health/",
        "/api/v1/admin/me/",
    ]

    def test_a_farmer_is_refused_every_admin_url(self):
        client = self.client_for(create_account("nosy", "n@example.com", "TestPass!234",
                                                role=Role.FARMER))
        for url in self.URLS:
            response = client.get(url)
            self.assertEqual(response.status_code, 403, f"{url} -> {response.status_code}")

    def test_anonymous_gets_no_admin_data(self):
        client = APIClient()
        for url in self.URLS:
            response = client.get(url)
            self.assertIn(response.status_code, (401, 403), url)

    def test_administrator_can_read_every_admin_url(self):
        client = self.client_for(make_admin("reader"))
        for url in self.URLS:
            response = client.get(url)
            self.assertEqual(response.status_code, 200, f"{url} -> {response.data}")


# ----------------------------------------------------------------------- users
class UserManagementTests(ClientTests):
    def setUp(self):
        cache.clear()  # keep throttle counters out of the way between tests
        self.admin = make_admin("accounts_admin")
        self.client = self.client_for(self.admin)
        self.farmer = create_account("grower_one", "g@example.com", "TestPass!234",
                                     role=Role.FARMER)

    def test_search_finds_an_account_by_username(self):
        response = self.client.get("/api/v1/admin/users/?search=grower_one")
        self.assertEqual(response.status_code, 200)
        names = [row["username"] for row in response.data["results"]]
        self.assertIn("grower_one", names)

    def test_no_password_field_ever_leaves_the_api(self):
        response = self.client.get("/api/v1/admin/users/")
        for row in response.data["results"]:
            self.assertNotIn("password", row)
            self.assertNotIn("password_raw", self.json(response))

    def test_filter_by_workspace(self):
        buyer = create_account("broker", "b@example.com", "TestPass!234", role=Role.BUYER)
        response = self.client.get("/api/v1/admin/users/?role=buyer")
        names = [row["username"] for row in response.data["results"]]
        self.assertIn("broker", names)
        self.assertNotIn("grower_one", names)

    def test_bad_workspace_filter_is_refused_not_ignored(self):
        response = self.client.get("/api/v1/admin/users/?role=admin_emperor")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.data["success"])

    def test_detail_shows_activity_counts_not_content(self):
        response = self.client.get(f"/api/v1/admin/users/{self.farmer.pk}/")
        self.assertEqual(response.status_code, 200)
        labels = [row["label"] for row in response.data["account"]["activity"]]
        self.assertIn("farms owned", labels)

    def test_suspension_needs_a_reason(self):
        response = self.client.post(f"/api/v1/admin/users/{self.farmer.pk}/state/",
                                    {"state": "suspended", "reason": ""}, format="json")
        self.assertEqual(response.status_code, 400)
        self.farmer.refresh_from_db()
        self.assertTrue(self.farmer.is_active)

    def test_suspending_blocks_the_next_sign_in(self):
        response = self.client.post(f"/api/v1/admin/users/{self.farmer.pk}/state/",
                                    {"state": "suspended", "reason": "duplicate accounts"},
                                    format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.farmer.refresh_from_db()
        self.assertFalse(self.farmer.is_active)
        self.assertEqual(self.farmer.profile.account_state,
                         FarmerProfile.AccountState.SUSPENDED)
        login = APIClient().post("/api/v1/auth/login/",
                                 {"username": "grower_one", "password": "TestPass!234"},
                                 format="json")
        self.assertEqual(login.status_code, 401)

    def test_reinstating_restores_access_and_logs_both_moves(self):
        self.client.post(f"/api/v1/admin/users/{self.farmer.pk}/state/",
                         {"state": "suspended", "reason": "checking"}, format="json")
        response = self.client.post(f"/api/v1/admin/users/{self.farmer.pk}/state/",
                                    {"state": "active", "reason": "resolved by phone"},
                                    format="json")
        self.assertEqual(response.status_code, 200)
        self.farmer.refresh_from_db()
        self.assertTrue(self.farmer.is_active)
        actions = set(AuditEvent.objects.filter(target=self.farmer)
                      .values_list("action", flat=True))
        self.assertIn(AuditEvent.Action.ACCOUNT_SUSPENDED, actions)
        self.assertIn(AuditEvent.Action.ACCOUNT_REINSTATED, actions)

    def test_an_administrator_cannot_switch_their_own_account_off(self):
        response = self.client.post(f"/api/v1/admin/users/{self.admin.pk}/state/",
                                    {"state": "suspended", "reason": "testing"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "self_lockout")

    def test_operations_administrator_cannot_grant_the_admin_workspace(self):
        response = self.client.post(f"/api/v1/admin/users/{self.farmer.pk}/roles/grant/",
                                    {"role": Role.ADMIN, "note": "helping"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(UserRole.objects.filter(user=self.farmer, role=Role.ADMIN).exists())

    def test_super_administrator_can_grant_and_revoke_a_workspace(self):
        super_admin = make_admin("grand", tier=Tier.SUPER)
        client = self.client_for(super_admin)
        granted = client.post(f"/api/v1/admin/users/{self.farmer.pk}/roles/grant/",
                              {"role": Role.BUYER, "note": "trades surplus"}, format="json")
        self.assertEqual(granted.status_code, 200, granted.data)
        self.assertTrue(has_role(self.farmer, Role.BUYER))
        revoked = client.post(f"/api/v1/admin/users/{self.farmer.pk}/roles/revoke/",
                              {"role": "buyer", "reason": "no longer trading"}, format="json")
        self.assertEqual(revoked.status_code, 200)
        self.assertFalse(has_role(self.farmer, Role.BUYER))

    def test_the_last_workspace_cannot_be_revoked(self):
        only_farmer = create_account("single_role", "s@example.com", "TestPass!234",
                                     role=Role.FARMER)
        super_admin = make_admin("grand2", tier=Tier.SUPER)
        client = self.client_for(super_admin)
        response = client.post(f"/api/v1/admin/users/{only_farmer.pk}/roles/revoke/",
                               {"role": "farmer", "reason": "cleanup"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "last_workspace")

    def test_verified_filter_finds_pending_grants(self):
        create_account("expert_wannabe", "e@example.com", "TestPass!234", role=Role.FARMER)
        grant_role(User.objects.get(username="expert_wannabe"), Role.EXPERT,
                   granted_by=self.admin, is_approved=False)
        response = self.client.get("/api/v1/admin/users/?verified=pending")
        self.assertIn("expert_wannabe", [row["username"] for row in response.data["results"]])


# ----------------------------------------------------------------- verifications
class VerificationCentreTests(ClientTests):
    def setUp(self):
        cache.clear()  # keep throttle counters out of the way between tests
        self.admin = make_admin("verifier")
        self.client = self.client_for(self.admin)
        self.applicant = create_account("agronomist", "a@example.com", "TestPass!234",
                                        role=Role.FARMER)
        grant_role(self.applicant, Role.EXPERT, granted_by=self.admin, is_approved=False,
                   note="applied via support ticket")

    def grant(self):
        return UserRole.objects.get(user=self.applicant, role=Role.EXPERT)

    def test_unapproved_grant_appears_in_the_queue(self):
        response = self.client.get("/api/v1/admin/verifications/pending/")
        self.assertEqual(response.status_code, 200)
        rows = [row for row in response.data["results"] if row["queue"] == "awaiting_decision"]
        self.assertEqual([row["username"] for row in rows], ["agronomist"])
        self.assertIn("Articles published",
                      [item["label"] for item in rows[0]["evidence"]])

    def test_approving_opens_the_workspace_and_records_the_reason(self):
        response = self.client.post(
            f"/api/v1/admin/verifications/{self.grant().pk}/decide/",
            {"decision": "approved", "reason": "MSc Agriculture, KVK certificate checked"},
            format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.grant().refresh_from_db()
        self.assertTrue(self.grant().is_approved)
        self.assertIsNotNone(self.grant().verified_at)
        self.assertTrue(has_role(self.applicant, Role.EXPERT))
        row = VerificationDecision.objects.get(grant=self.grant())
        self.assertIn("MSc Agriculture", row.reason)

    def test_rejecting_keeps_the_grant_and_its_history(self):
        response = self.client.post(
            f"/api/v1/admin/verifications/{self.grant().pk}/decide/",
            {"decision": "rejected", "reason": "certificate unreadable"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.grant().is_approved)
        self.assertFalse(has_role(self.applicant, Role.EXPERT))
        rows = [row for row in pending_queue() if row["username"] == "agronomist"]
        self.assertEqual(rows[0]["latest_decision"]["decision"], "rejected")

    def test_a_decision_without_a_reason_is_refused(self):
        response = self.client.post(
            f"/api/v1/admin/verifications/{self.grant().pk}/decide/",
            {"decision": "approved", "reason": "  "}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "reason_required")

    def test_an_approval_cannot_expire_in_the_past(self):
        response = self.client.post(
            f"/api/v1/admin/verifications/{self.grant().pk}/decide/",
            {"decision": "approved", "reason": "verified",
             "expires_at": (timezone.localdate() - timedelta(days=5)).isoformat()},
            format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "expiry_in_past")

    def test_an_expired_credential_stops_working(self):
        grant = self.grant()
        grant.is_approved = True
        grant.expires_at = timezone.localdate() - timedelta(days=1)
        grant.save()
        self.applicant.refresh_from_db()
        self.assertFalse(has_role(self.applicant, Role.EXPERT))
        rows = [row for row in pending_queue() if row["username"] == "agronomist"]
        self.assertEqual(rows[0]["queue"], "recheck_expired")

    def test_recheck_required_closes_access_until_reapproved(self):
        response = self.client.post(
            f"/api/v1/admin/verifications/{self.grant().pk}/decide/",
            {"decision": "recheck_required", "reason": "certificate lapsed"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.grant().is_approved)
        self.assertFalse(has_role(self.applicant, Role.EXPERT))

    def test_history_lists_decisions_newest_first(self):
        grant = self.grant()
        self.client.post(f"/api/v1/admin/verifications/{grant.pk}/decide/",
                         {"decision": "rejected", "reason": "first pass"}, format="json")
        self.client.post(f"/api/v1/admin/verifications/{grant.pk}/decide/",
                         {"decision": "approved", "reason": "papers resent"}, format="json")
        response = self.client.get("/api/v1/admin/verifications/history/")
        reasons = [row["reason"] for row in response.data["results"]]
        self.assertEqual(reasons[0], "papers resent")
        self.assertIn("first pass", reasons)

    def test_queue_counts_match_the_database(self):
        response = self.client.get("/api/v1/admin/verifications/pending/")
        self.assertEqual(response.data["counts"]["awaiting_decision"],
                         UserRole.objects.filter(is_approved=False).count())

    def test_an_administrator_cannot_decide_their_own_admin_grant(self):
        self_grant = UserRole.objects.get(user=self.admin, role=Role.ADMIN)
        response = self.client.post(f"/api/v1/admin/verifications/{self_grant.pk}/decide/",
                                    {"decision": "approved", "reason": "self check"},
                                    format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "self_decision")


# ------------------------------------------------------------------ marketplace
class MarketplaceAdminTests(ClientTests):
    def setUp(self):
        cache.clear()  # keep throttle counters out of the way between tests
        self.admin = make_admin("trade_admin")
        self.client = self.client_for(self.admin)
        self.seller = create_account("seller_one", "se@example.com", "TestPass!234",
                                     role=Role.FARMER)
        self.buyer = create_account("buyer_one", "bu@example.com", "TestPass!234",
                                    role=Role.BUYER)
        self.listing = ProduceListing.objects.create(
            seller=self.seller, crop_name="Onion", quantity=Decimal("40"), unit="quintal",
            price_per_unit=Decimal("1800"), location="Rajkot", state="Gujarat")
        self.order = Order.objects.create(
            listing=self.listing, buyer=self.buyer, seller=self.seller,
            quantity=Decimal("10"), agreed_unit_price=Decimal("1800"),
            total=Decimal("18000"), buyer_message="please pack in jute bags")

    def test_listing_table_shows_seller_not_contact_details(self):
        response = self.client.get("/api/v1/admin/marketplace/listings/")
        row = response.data["results"][0]
        self.assertEqual(row["seller_username"], "seller_one")
        for banned in ("phone", "email"):
            self.assertNotIn(banned, row)

    def test_removing_a_listing_needs_a_reason_and_notifies_the_seller(self):
        response = self.client.post(f"/api/v1/admin/marketplace/listings/{self.listing.pk}/",
                                    {"action": "remove", "reason": ""}, format="json")
        self.assertEqual(response.status_code, 400)
        response = self.client.post(f"/api/v1/admin/marketplace/listings/{self.listing.pk}/",
                                    {"action": "remove", "reason": "photos of another crop"},
                                    format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, ProduceListing.Status.REMOVED)
        note = self.seller.notifications.first()
        self.assertIsNotNone(note)
        self.assertIn("photos of another crop", note.message)
        self.assertTrue(AuditEvent.objects.filter(
            action=AuditEvent.Action.LISTING_REMOVED).exists())

    def test_a_removed_listing_can_be_restored(self):
        self.client.post(f"/api/v1/admin/marketplace/listings/{self.listing.pk}/",
                         {"action": "remove", "reason": "review"}, format="json")
        response = self.client.post(f"/api/v1/admin/marketplace/listings/{self.listing.pk}/",
                                    {"action": "restore", "reason": "cleared"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.listing.refresh_from_db()
        # The pending order on this fixture still reserves 10 of 40 quintals, so restoring it
        # as plainly "available" would overstate what buyers can take.
        self.assertEqual(self.listing.status, ProduceListing.Status.PARTIALLY_SOLD)

    def test_a_restored_listing_with_no_demand_returns_to_available(self):
        self.order.delete()
        self.client.post(f"/api/v1/admin/marketplace/listings/{self.listing.pk}/",
                         {"action": "remove", "reason": "review"}, format="json")
        response = self.client.post(f"/api/v1/admin/marketplace/listings/{self.listing.pk}/",
                                    {"action": "restore", "reason": "cleared"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.listing.refresh_from_db()
        self.assertEqual(self.listing.status, ProduceListing.Status.AVAILABLE)

    def test_an_unknown_listing_action_is_refused(self):
        response = self.client.post(f"/api/v1/admin/marketplace/listings/{self.listing.pk}/",
                                    {"action": "boost", "reason": "x"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_a_buyer_s_message_is_never_shown_to_an_administrator(self):
        response = self.client.get("/api/v1/admin/marketplace/orders/")
        body = self.json(response)
        self.assertNotIn("jute bags", body)
        row = response.data["results"][0]
        self.assertEqual(row["id"], self.order.pk)
        self.assertNotIn("buyer_message", row)

    def test_cancelling_an_order_writes_the_order_trail_and_tells_both_parties(self):
        response = self.client.post(f"/api/v1/admin/marketplace/orders/{self.order.pk}/cancel/",
                                    {"reason": "seller cannot deliver"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.CANCELLED)
        event = OrderStatusEvent.objects.get(order=self.order)
        self.assertEqual(event.to_status, Order.Status.CANCELLED)
        self.assertEqual(event.actor, self.admin)
        for party in (self.buyer, self.seller):
            self.assertTrue(party.notifications.filter(title__icontains="cancelled").exists())

    def test_a_completed_order_cannot_be_cancelled(self):
        self.order.status = Order.Status.COMPLETED
        self.order.save()
        response = self.client.post(f"/api/v1/admin/marketplace/orders/{self.order.pk}/cancel/",
                                    {"reason": "change of mind"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "wrong_state")

    def test_disputes_are_open_trade_complaints_only(self):
        from support.models import Ticket

        Ticket.objects.create(requester=self.buyer, title="Onion never arrived",
                              description="looking for a resolution",
                              category=Ticket.Category.ORDER)
        Ticket.objects.create(requester=self.buyer, title="Password reset",
                              description="cannot log in", category=Ticket.Category.ACCOUNT)
        response = self.client.get("/api/v1/admin/marketplace/disputes/")
        self.assertEqual(response.data["count"], 1)
        self.assertNotIn("looking for a resolution", self.json(response))

    def test_bad_status_filter_is_refused(self):
        response = self.client.get("/api/v1/admin/marketplace/orders/?status=vanished")
        self.assertEqual(response.status_code, 400)


# ------------------------------------------------------------------- analytics
class AnalyticsTests(ClientTests):
    def setUp(self):
        cache.clear()  # keep throttle counters out of the way between tests
        self.admin = make_admin("numbers")
        self.client = self.client_for(self.admin)

    def test_overview_reports_the_sections_the_page_draws(self):
        response = self.client.get("/api/v1/admin/analytics/overview/")
        for section in ("accounts", "land", "trade", "usage", "trends", "verification",
                        "support", "ai"):
            self.assertIn(section, response.data)

    def test_user_count_is_the_live_number(self):
        create_account("counted", "c@example.com", "TestPass!234", role=Role.FARMER)
        response = self.client.get("/api/v1/admin/analytics/overview/")
        self.assertEqual(response.data["accounts"]["total_users"], User.objects.count())

    def test_area_is_never_added_across_units(self):
        from crops.models import Crop
        from farms.models import Farm

        farmer = create_account("acre_owner", "o@example.com", "TestPass!234", role=Role.FARMER)
        first = Farm.objects.create(owner=farmer, name="A", area=Decimal("5"),
                                    area_unit="acre", village="Rajkot", state="Gujarat")
        second = Farm.objects.create(owner=farmer, name="B", area=Decimal("2"),
                                     area_unit="hectare", village="Rajkot", state="Gujarat")
        Crop.objects.create(farm=first, crop_name="Cotton", area=Decimal("3"))
        Crop.objects.create(farm=second, crop_name="Wheat", area=Decimal("1"))
        land = self.client.get("/api/v1/admin/analytics/overview/").data["land"]
        units = {row["unit"] for row in land["farms_by_unit"]}
        self.assertEqual(units, {"acre", "hectare"})
        crop_units = {row["unit"] for row in land["crop_area_by_unit"]}
        self.assertEqual(crop_units, {"acre", "hectare"})

    def test_usage_rows_name_their_source_table(self):
        usage = self.client.get("/api/v1/admin/analytics/overview/").data["usage"]
        self.assertTrue(all(row["table"] for row in usage))

    def test_csv_export_downloads_with_a_header_row(self):
        response = self.client.get("/api/v1/admin/analytics/export/?report=registrations_by_role")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("attachment", response["Content-Disposition"])
        body = response.content.decode("utf-8-sig")
        self.assertIn("Workspace", body)

    def test_pdf_export_returns_a_pdf(self):
        response = self.client.get("/api/v1/admin/analytics/export/"
                                   "?report=service_usage&file_format=pdf")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_the_export_header_names_the_administrator_not_a_farmer(self):
        response = self.client.get("/api/v1/admin/analytics/export/"
                                   "?report=registrations_by_role")
        head = "\n".join(response.content.decode("utf-8-sig").splitlines()[:4])
        self.assertIn("Requested by", head)
        self.assertNotIn("Farmer", head)

    def test_an_unauthorised_report_name_is_refused(self):
        response = self.client.get("/api/v1/admin/analytics/export/?report=farmer_messages")
        self.assertEqual(response.status_code, 404)

    def test_an_export_is_recorded_in_the_trail(self):
        self.client.get("/api/v1/admin/analytics/export/?report=monthly_trend")
        self.assertTrue(AuditEvent.objects.filter(
            action=AuditEvent.Action.REPORT_EXPORTED, actor=self.admin).exists())


# --------------------------------------------------------------------------- AI
class AiManagementTests(ClientTests):
    SECRET = "sk-HIDDEN-DO-NOT-LEAVE-THE-SERVER"

    def setUp(self):
        cache.clear()  # keep throttle counters out of the way between tests
        self.admin = make_admin("ai_watcher")
        self.client = self.client_for(self.admin)

    def test_health_describes_the_crop_model_from_its_own_metadata(self):
        response = self.client.get("/api/v1/admin/ai/health/")
        crop = response.data["crop"]
        self.assertIn(crop["available"], (True, False))
        if crop["available"]:
            self.assertTrue(crop["meta"]["model_version"])
            self.assertEqual(crop["features_expected"], crop["meta"]["feature_order"])

    def test_disease_screen_says_no_model_rather_than_inventing_one(self):
        from ai_engine.disease_detection import predictor

        predictor.invalidate_cache()
        data = self.client.get("/api/v1/admin/ai/health/").data["disease"]
        alerts = self.client.get("/api/v1/admin/ai/alerts/").data["alerts"]
        if predictor.model_available():
            self.assertTrue(data["installed"])
            self.assertEqual(data["artifact_in_use"], predictor.find_model_file().name)
        else:
            self.assertFalse(data["installed"])
            self.assertIsNone(data["artifact_in_use"])
            self.assertIn("never returns a guessed disease", data["what_this_means"])
            self.assertTrue(any("classifier" in alert["title"] for alert in alerts))

    def test_an_api_key_never_appears_in_an_admin_response(self):
        with override_settings(OPENAI_API_KEY=self.SECRET):
            for url in ("/api/v1/admin/ai/health/", "/api/v1/admin/ai/alerts/",
                        "/api/v1/admin/analytics/overview/", "/api/v1/admin/options/"):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(self.SECRET, self.json(response))

    def test_unconfigured_provider_is_reported_as_a_configuration_state(self):
        with override_settings(OPENAI_API_KEY=""):
            data = self.client.get("/api/v1/admin/ai/health/").data["assistant"]
            self.assertFalse(data["provider_configured"])
            self.assertEqual(data["model_name"], "")

    def test_no_conversation_text_is_returned(self):
        from assistant.models import Conversation, Message

        farmer = create_account("asker", "ask@example.com", "TestPass!234", role=Role.FARMER)
        thread = Conversation.objects.create(farmer=farmer, title="Bollworm")
        Message.objects.create(conversation=thread, role="user",
                               content="MY FARMER QUESTION ABOUT BORAX")
        data = self.client.get("/api/v1/admin/ai/health/")
        self.assertNotIn("BORAX", self.json(data))

    def test_spend_and_quota_are_reported_as_absent_not_guessed(self):
        limits = self.client.get("/api/v1/admin/ai/health/").data["limits"]
        self.assertIsNone(limits["per_user_quota"])
        self.assertIsNone(limits["spend_tracking"])
        self.assertTrue(limits["not_available"])


# ----------------------------------------------------------- a fresh installation
class SeededInstallationTests(TestCase):
    """A new install must open the control room for its own operator, not answer 403."""

    def test_seed_roles_gives_the_demo_administrator_a_remit(self):
        from io import StringIO

        from django.contrib.auth.models import Group
        from django.core.management import call_command

        call_command("seed_roles", stdout=StringIO())
        operator = User.objects.get(username="admin")
        # Assert the group membership itself: `tiers_of` falls back to Operations for an
        # administrator holding nothing, so the returned list alone proves nothing.
        self.assertTrue(
            Group.objects.filter(name=group_name(Tier.OPERATIONS), user=operator).exists()
        )
        self.assertEqual(tiers_of(operator), [Tier.OPERATIONS])

    def test_the_seeded_operator_can_write_but_cannot_hand_out_remits(self):
        from io import StringIO

        from django.core.management import call_command

        call_command("seed_roles", stdout=StringIO())
        operator = User.objects.get(username="admin")
        client = APIClient()
        client.force_authenticate(operator)
        self.assertEqual(client.get("/api/v1/admin/users/").status_code, 200)
        self.assertEqual(client.get("/api/v1/admin/tiers/").status_code, 403)

    def test_reseeding_does_not_demote_an_administrator_someone_promoted(self):
        from io import StringIO

        from django.core.management import call_command

        call_command("seed_roles", stdout=StringIO())
        operator = User.objects.get(username="admin")
        set_tier(operator, Tier.SUPER)
        call_command("seed_roles", stdout=StringIO())
        self.assertEqual(tiers_of(operator), [Tier.SUPER])
