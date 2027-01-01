"""Cooperative workspace tests.

The three things every test here is really about:
* Django, not React, decides access - a stranger's id is a 404, a farmer's write is a 403;
* a `pending` request is not a member and an unverified registration number is not a
  verification;
* every dashboard number is this database's own rows, so an empty account reads 0.
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APIClient

from accounts.models import Role
from accounts.services import grant_role
from cooperatives import services
from cooperatives.dashboard import build
from cooperatives.models import (BulkPurchaseRequest, BulkSaleListing, Cooperative,
                                 CooperativeMember)
from cooperatives.serializers import CooperativeSerializer
from notifications.models import Notification

SOCIETIES = "/api/v1/cooperative/societies/"
MEMBERSHIPS = "/api/v1/cooperative/memberships/"
PURCHASES = "/api/v1/cooperative/bulk-purchases/"
SALES = "/api/v1/cooperative/bulk-sales/"
TODAY = timezone.localdate()


def make_society(manager, **overrides):
    defaults = dict(name="Sahyadri Farmers Producer Co", district="Nasik",
                    state="Maharashtra", manager=manager, contact_phone="9000000001")
    defaults.update(overrides)
    return Cooperative.objects.create(**defaults)


def make_membership(society, farmer, status=CooperativeMember.Status.PENDING, **overrides):
    defaults = dict(cooperative=society, farmer=farmer, status=status)
    if status == CooperativeMember.Status.APPROVED:
        defaults["joined_on"] = TODAY
    defaults.update(overrides)
    return CooperativeMember.objects.create(**defaults)


def make_purchase(society, user, **overrides):
    defaults = dict(cooperative=society, created_by=user, title="Urea for kharif",
                    input_type=BulkPurchaseRequest.InputType.FERTILIZER,
                    quantity=Decimal("120.00"), unit="bag")
    defaults.update(overrides)
    return BulkPurchaseRequest.objects.create(**defaults)


def make_sale(society, user, **overrides):
    defaults = dict(cooperative=society, created_by=user, crop_name="Onion",
                    quantity_tonnes=Decimal("18.50"),
                    price_per_quintal=Decimal("2200.00"))
    defaults.update(overrides)
    return BulkSaleListing.objects.create(**defaults)


def client_for(user=None, **created):
    user = user or User.objects.create_user(created.pop("username"),
                                            created.pop("email", "u@example.com"),
                                            "StrongPass!234")
    api = APIClient()
    api.force_authenticate(user)
    return api


def metrics_of(payload):
    return {item["key"]: item for item in payload["metrics"]}


class SocietyApiTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user("fpo_lead", "f1@example.com", "StrongPass!234")
        self.other_manager = User.objects.create_user("fpo_other", "f2@example.com",
                                                      "StrongPass!234")
        self.farmer = User.objects.create_user("grower", "g1@example.com", "StrongPass!234")
        self.admin = User.objects.create_user("root", "r1@example.com", "StrongPass!234",
                                              is_staff=True)
        grant_role(self.manager, Role.COOPERATIVE)
        grant_role(self.other_manager, Role.COOPERATIVE)
        self.manager_client = client_for(self.manager)
        self.other_client = client_for(self.other_manager)
        self.farmer_client = client_for(self.farmer)
        self.admin_client = client_for(self.admin)

    def test_society_list_is_public_and_member_count_counts_approved_only(self):
        society = make_society(self.manager)
        a = User.objects.create_user("a_member", "a@example.com", "StrongPass!234")
        b = User.objects.create_user("b_member", "b@example.com", "StrongPass!234")
        c = User.objects.create_user("c_waiter", "c@example.com", "StrongPass!234")
        for member in (a, b):
            make_membership(society, member, status=CooperativeMember.Status.APPROVED)
        make_membership(society, c)  # pending is not a member

        response = APIClient().get(SOCIETIES)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["count"], 1)
        row = response.data["results"][0]
        self.assertEqual(row["member_count"], 2)
        self.assertEqual(row["manager_username"], "fpo_lead")
        self.assertEqual(row["name"], "Sahyadri Farmers Producer Co")
        retrieve = APIClient().get(f"{SOCIETIES}{society.id}/")
        self.assertEqual(retrieve.data["member_count"], 2)
        self.assertNotIn("farmer", str(retrieve.data))  # no member identities leaked

    def test_farmer_may_not_register_a_society(self):
        response = self.farmer_client.post(SOCIETIES, {
            "name": "Fake Society", "district": "Pune", "state": "Maharashtra",
        }, format="json")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertIn("FPO / Cooperative Manager", response.data["error"]["message"])
        self.assertFalse(Cooperative.objects.filter(name="Fake Society").exists())

    def test_anonymous_may_not_register_a_society(self):
        response = APIClient().post(SOCIETIES, {
            "name": "Anonymous Society", "district": "Pune", "state": "Maharashtra",
        }, format="json")
        self.assertEqual(response.status_code, 401)

    def test_manager_create_makes_them_the_manager(self):
        response = self.manager_client.post(SOCIETIES, {
            "name": "Vidarbai Cotton FPO", "registration_no": "MH-FPO-4471",
            "district": "Wardha", "state": "Maharashtra", "about": "340 cotton growers.",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        society = Cooperative.objects.get(name="Vidarbai Cotton FPO")
        self.assertEqual(society.manager, self.manager)
        self.assertEqual(response.data["manager_username"], "fpo_lead")
        self.assertEqual(response.data["member_count"], 0)
        self.assertEqual(response.data["registration_no"], "MH-FPO-4471")

    def test_required_society_fields(self):
        response = self.manager_client.post(SOCIETIES, {"name": "No District FPO"},
                                            format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("district", response.data["error"]["errors"])

    def test_registration_no_is_declared_unverified(self):
        help_text = CooperativeSerializer().fields["registration_no"].help_text.lower()
        self.assertIn("does not verify", help_text)

    def test_duplicate_society_name_is_rejected(self):
        make_society(self.manager)
        response = self.manager_client.post(SOCIETIES, {
            "name": "Sahyadri Farmers Producer Co", "district": "Nasik",
            "state": "Maharashtra",
        }, format="json")
        self.assertEqual(response.status_code, 400, response.data)

    def test_only_that_society_s_manager_may_edit_or_delete_it(self):
        society = make_society(self.manager)
        mine = make_society(self.other_manager, name="Konkan Horto FPO")
        for client, label in ((self.other_client, "another manager"),
                              (self.farmer_client, "a farmer")):
            response = client.patch(f"{SOCIETIES}{society.id}/", {"district": "Mumbai City"},
                                    format="json")
            self.assertEqual(response.status_code, 404, f"{label}: {response.data}")
        society.refresh_from_db()
        self.assertEqual(society.district, "Nasik")

        response = self.manager_client.patch(f"{SOCIETIES}{society.id}/",
                                            {"district": "Nashik"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        society.refresh_from_db()
        self.assertEqual(society.district, "Nashik")

        # An administrator is not blocked by the same check.
        response = self.admin_client.patch(f"{SOCIETIES}{society.id}/", {"state": "MH"},
                                           format="json")
        self.assertEqual(response.status_code, 200, response.data)

        response = self.other_client.delete(f"{SOCIETIES}{society.id}/")
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Cooperative.objects.filter(pk=mine.pk).exists())
        response = self.manager_client.delete(f"{SOCIETIES}{society.id}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Cooperative.objects.filter(pk=society.pk).exists())

    def test_society_filters_and_ordering(self):
        make_society(self.manager, name="North Gujarat FPO", district="Banaskantha",
                     state="Gujarat")
        make_society(self.manager, name="South Gujarat FPO", district="Surat",
                     state="Gujarat")
        make_society(self.other_manager, name="Nasik FPO", state="Maharashtra")

        gujarat = APIClient().get(SOCIETIES, {"state": "gujarat"})
        self.assertEqual(gujarat.data["count"], 2)
        surat = APIClient().get(SOCIETIES, {"district": "Surat"})
        self.assertEqual([row["name"] for row in surat.data["results"]], ["South Gujarat FPO"])
        search = APIClient().get(SOCIETIES, {"search": "north"})
        self.assertEqual(search.data["count"], 1)
        ordered = APIClient().get(SOCIETIES, {"ordering": "name"})
        self.assertEqual([row["name"] for row in ordered.data["results"]],
                         ["Nasik FPO", "North Gujarat FPO", "South Gujarat FPO"])
        # An unknown ordering key is ignored rather than raising a 500.
        bogus = APIClient().get(SOCIETIES, {"ordering": "password"})
        self.assertEqual(bogus.data["count"], 3)

    def test_members_roster_is_manager_only(self):
        society = make_society(self.manager)
        member = make_membership(society, self.farmer, status=CooperativeMember.Status.APPROVED)
        make_membership(society, User.objects.create_user("waiter2", "w2@example.com",
                                                          "StrongPass!234"))
        response = self.manager_client.get(f"{SOCIETIES}{society.id}/members/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["count"], 1)
        row = response.data["results"][0]
        self.assertEqual(row["farmer_username"], "grower")
        self.assertEqual(row["joined_on"], TODAY.isoformat())

        other = make_society(self.other_manager, name="Second Society")
        make_membership(other, self.farmer, status=CooperativeMember.Status.APPROVED)
        response = self.farmer_client.get(f"{SOCIETIES}{society.id}/members/")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertIn("Only the manager", response.data["error"]["message"])
        self.assertEqual(APIClient().get(f"{SOCIETIES}{society.id}/members/").status_code, 401)


class MembershipFlowTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user("fpo_ms", "ms@example.com", "StrongPass!234")
        self.neighbour_manager = User.objects.create_user("fpo_neigh", "nb@example.com",
                                                          "StrongPass!234")
        self.farmer = User.objects.create_user("joiner", "j1@example.com", "StrongPass!234")
        self.insider = User.objects.create_user("member1", "m1@example.com", "StrongPass!234")
        self.outsider = User.objects.create_user("nobody", "n2@example.com", "StrongPass!234")
        self.admin = User.objects.create_user("root_ms", "rms@example.com", "StrongPass!234",
                                             is_staff=True)
        grant_role(self.manager, Role.COOPERATIVE)
        grant_role(self.neighbour_manager, Role.COOPERATIVE)
        self.society = make_society(self.manager, name="Malwa Grain FPO")
        self.other_society = make_society(self.neighbour_manager, name="Bhangra FPO")
        make_membership(self.other_society, self.insider,
                        status=CooperativeMember.Status.APPROVED)
        self.manager_client = client_for(self.manager)
        self.farmer_client = client_for(self.farmer)
        self.insider_client = client_for(self.insider)
        self.outsider_client = client_for(self.outsider)
        self.admin_client = client_for(self.admin)

    def test_farmer_join_creates_pending_row_and_notifies_the_manager(self):
        response = self.farmer_client.post(f"{SOCIETIES}{self.society.id}/join/",
                                          {"note": "two acres of wheat"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(response.data["status_display"], "Awaiting the manager")
        self.assertIsNone(response.data["joined_on"])
        self.assertEqual(response.data["farmer_username"], "joiner")
        membership = CooperativeMember.objects.get(cooperative=self.society, farmer=self.farmer)
        self.assertEqual(membership.status, CooperativeMember.Status.PENDING)
        self.assertEqual(membership.joined_on, None)
        notices = Notification.objects.filter(user=self.manager, category="task")
        self.assertEqual(notices.count(), 1)
        self.assertIn("joiner", notices.first().message)
        self.assertIn("Malwa Grain FPO", notices.first().title)

    def test_posting_to_the_membership_list_is_the_same_request(self):
        response = self.farmer_client.post(MEMBERSHIPS, {
            "cooperative": self.society.id, "note": "from the queue page",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["cooperative_name"], "Malwa Grain FPO")
        self.assertEqual(CooperativeMember.objects.filter(farmer=self.farmer).count(), 1)

    def test_anonymous_may_not_join(self):
        response = APIClient().post(f"{SOCIETIES}{self.society.id}/join/", {}, format="json")
        self.assertEqual(response.status_code, 401)

    def test_a_second_request_is_refused_and_names_the_current_status(self):
        services.request_membership(cooperative_id=self.society.id, farmer=self.farmer)
        response = self.farmer_client.post(f"{SOCIETIES}{self.society.id}/join/",
                                           {"note": "asking again"}, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("pending", str(response.data["error"]["errors"]))
        self.assertEqual(CooperativeMember.objects.filter(farmer=self.farmer).count(), 1)

    def test_an_approved_member_requesting_again_is_refused_with_approved(self):
        make_membership(self.society, self.farmer, status=CooperativeMember.Status.APPROVED)
        response = self.farmer_client.post(f"{SOCIETIES}{self.society.id}/join/",
                                           format="json", data={})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("approved", str(response.data["error"]["errors"]))

    def test_the_society_manager_may_not_join_their_own_society(self):
        response = self.manager_client.post(f"{SOCIETIES}{self.society.id}/join/",
                                            format="json", data={})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("you are not a member", str(response.data["error"]["errors"]).lower())

    def test_a_farmer_cannot_approve_their_own_request(self):
        membership = services.request_membership(cooperative_id=self.society.id,
                                                 farmer=self.farmer)
        response = self.farmer_client.post(f"{MEMBERSHIPS}{membership.id}/approve/",
                                           format="json", data={})
        self.assertEqual(response.status_code, 403, response.data)
        self.assertIn("Only the manager", response.data["error"]["message"])
        membership.refresh_from_db()
        self.assertEqual(membership.status, CooperativeMember.Status.PENDING)

    def test_a_manager_of_another_society_cannot_decide(self):
        membership = make_membership(self.society, self.farmer)
        other_client = client_for(self.neighbour_manager)
        response = other_client.post(f"{MEMBERSHIPS}{membership.id}/approve/",
                                     format="json", data={})
        # The row is not in their queryset at all, so it is not even visible.
        self.assertEqual(response.status_code, 404, response.data)
        with self.assertRaises(PermissionDenied):
            services.decide_membership(membership_id=membership.id,
                                       manager=self.neighbour_manager, approve=True)
        membership.refresh_from_db()
        self.assertEqual(membership.status, CooperativeMember.Status.PENDING)

    def test_approval_stamps_today_and_rejects_a_second_decision(self):
        membership = services.request_membership(cooperative_id=self.society.id,
                                                 farmer=self.farmer, note="wheat")
        response = self.manager_client.post(f"{MEMBERSHIPS}{membership.id}/approve/",
                                            {"note": "verified land records"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        membership.refresh_from_db()
        self.assertEqual(membership.status, CooperativeMember.Status.APPROVED)
        self.assertEqual(membership.joined_on, TODAY)
        self.assertIn("verified land records", membership.note)
        self.assertIn("wheat", membership.note)
        self.assertEqual(membership.note[:5], "wheat")
        self.assertEqual(
            Notification.objects.filter(user=self.farmer, category="task").count(), 1)

        again = self.manager_client.post(f"{MEMBERSHIPS}{membership.id}/approve/",
                                         format="json", data={})
        self.assertEqual(again.status_code, 400, again.data)
        self.assertIn("already 'approved'", str(again.data["error"]["errors"]))
        double_reject = self.manager_client.post(f"{MEMBERSHIPS}{membership.id}/reject/",
                                                 format="json", data={})
        self.assertEqual(double_reject.status_code, 400, double_reject.data)

    def test_rejection_keeps_joined_on_blank(self):
        membership = services.request_membership(cooperative_id=self.society.id,
                                                 farmer=self.farmer)
        response = self.manager_client.post(f"{MEMBERSHIPS}{membership.id}/reject/",
                                            {"note": "outside our block"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        membership.refresh_from_db()
        self.assertEqual(membership.status, CooperativeMember.Status.REJECTED)
        self.assertIsNone(membership.joined_on)
        self.assertEqual(membership.note, "outside our block")

    def test_a_rejected_farmer_asking_again_reopens_the_same_row(self):
        membership = make_membership(self.society, self.farmer,
                                     status=CooperativeMember.Status.REJECTED)
        response = self.farmer_client.post(f"{SOCIETIES}{self.society.id}/join/",
                                           {"note": "second attempt"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        membership.refresh_from_db()
        # One row per farmer per society is the model's constraint, so the re-request
        # reopens it instead of queueing the manager twice.
        self.assertEqual(membership.status, CooperativeMember.Status.PENDING)
        self.assertEqual(membership.note, "second attempt")
        self.assertIsNone(membership.joined_on)
        self.assertEqual(CooperativeMember.objects.filter(
            cooperative=self.society, farmer=self.farmer).count(), 1)
        self.assertEqual(response.data["id"], membership.id)
        self.assertEqual(
            Notification.objects.filter(user=self.manager, category="task").count(), 1)

    def test_leaving_a_society(self):
        membership = make_membership(self.society, self.farmer,
                                     status=CooperativeMember.Status.APPROVED)
        response = self.farmer_client.post(f"{MEMBERSHIPS}{membership.id}/leave/",
                                           format="json", data={})
        self.assertEqual(response.status_code, 200, response.data)
        membership.refresh_from_db()
        self.assertEqual(membership.status, CooperativeMember.Status.LEFT)
        # Terminal: leaving twice is a 400, and the society's member count drops.
        again = self.farmer_client.post(f"{MEMBERSHIPS}{membership.id}/leave/",
                                        format="json", data={})
        self.assertEqual(again.status_code, 400, again.data)
        self.assertEqual(
            APIClient().get(f"{SOCIETIES}{self.society.id}/").data["member_count"], 0)
        # A manager of another society cannot even see the row; their own manager can.
        insider = CooperativeMember.objects.get(cooperative=self.other_society,
                                                farmer=self.insider)
        response = self.manager_client.post(f"{MEMBERSHIPS}{insider.id}/leave/",
                                            format="json", data={})
        self.assertEqual(response.status_code, 404, response.data)
        insider.refresh_from_db()
        self.assertEqual(insider.status, CooperativeMember.Status.APPROVED)
        neighbour = client_for(self.neighbour_manager)
        response = neighbour.post(f"{MEMBERSHIPS}{insider.id}/leave/", format="json", data={})
        self.assertEqual(response.status_code, 200, response.data)
        insider.refresh_from_db()
        self.assertEqual(insider.status, CooperativeMember.Status.LEFT)

    def test_membership_rows_are_invisible_to_people_outside_the_society(self):
        services.request_membership(cooperative_id=self.society.id, farmer=self.farmer)
        outsider = self.outsider_client.get(MEMBERSHIPS)
        self.assertEqual(outsider.status_code, 200)
        self.assertEqual(outsider.data["count"], 0)
        # A member of a different society sees only their own row.
        insider = self.insider_client.get(MEMBERSHIPS)
        self.assertEqual(insider.data["count"], 1)
        self.assertEqual(insider.data["results"][0]["cooperative_name"], "Bhangra FPO")
        # The society's own basics stay public, but its roster is not readable from
        # a different society.
        roster = self.insider_client.get(f"{SOCIETIES}{self.society.id}/members/")
        self.assertEqual(roster.status_code, 403, roster.data)
        # Both sides of the same row see it.
        manager_rows = self.manager_client.get(MEMBERSHIPS)
        self.assertEqual(manager_rows.data["count"], 1)
        self.assertEqual(manager_rows.data["results"][0]["farmer_username"], "joiner")
        farmer_rows = self.farmer_client.get(MEMBERSHIPS)
        self.assertEqual(farmer_rows.data["count"], 1)

    def test_membership_status_filter_and_admin_view_all(self):
        services.request_membership(cooperative_id=self.society.id, farmer=self.farmer)
        make_membership(self.society, self.insider, status=CooperativeMember.Status.APPROVED)
        pending = self.manager_client.get(MEMBERSHIPS, {"status": "pending"})
        self.assertEqual(pending.data["count"], 1)
        both = self.manager_client.get(MEMBERSHIPS, {"status": "pending,approved"})
        self.assertEqual(both.data["count"], 2)
        by_society = self.manager_client.get(MEMBERSHIPS, {"cooperative": self.society.id})
        self.assertEqual(by_society.data["count"], 2)
        admin = self.admin_client.get(MEMBERSHIPS)
        # Every row in the database, including the request made to the other society.
        self.assertEqual(admin.data["count"], 3)

    def test_an_administrator_may_decide_for_any_society(self):
        membership = services.request_membership(cooperative_id=self.society.id,
                                                 farmer=self.farmer)
        response = self.admin_client.post(f"{MEMBERSHIPS}{membership.id}/approve/",
                                          format="json", data={})
        self.assertEqual(response.status_code, 200, response.data)
        membership.refresh_from_db()
        self.assertEqual(membership.status, CooperativeMember.Status.APPROVED)


class BulkPurchaseTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user("fpo_buy", "buy@example.com", "StrongPass!234")
        self.rival = User.objects.create_user("fpo_rival", "riv@example.com", "StrongPass!234")
        self.member = User.objects.create_user("member_buy", "mb@example.com", "StrongPass!234")
        self.stranger = User.objects.create_user("out_buy", "ob@example.com", "StrongPass!234")
        self.admin = User.objects.create_user("root_buy", "rbuy@example.com", "StrongPass!234",
                                              is_staff=True)
        grant_role(self.manager, Role.COOPERATIVE)
        grant_role(self.rival, Role.COOPERATIVE)
        self.society = make_society(self.manager, name="Kisan Input FPO")
        self.rival_society = make_society(self.rival, name="Rival FPO")
        make_membership(self.society, self.member, status=CooperativeMember.Status.APPROVED)
        self.manager_client = client_for(self.manager)
        self.rival_client = client_for(self.rival)
        self.member_client = client_for(self.member)
        self.stranger_client = client_for(self.stranger)
        self.admin_client = client_for(self.admin)

    def ask(self, client, **overrides):
        payload = {
            "cooperative": self.society.id, "title": "Drip sets for 40 acres",
            "input_type": BulkPurchaseRequest.InputType.DRIP, "quantity": "40.00",
            "unit": "set", "needed_by": (TODAY + timedelta(days=10)).isoformat(),
            "budget": "600000.00", "notes": "subsidised rate if we aggregate",
        }
        payload.update(overrides)
        return client.post(PURCHASES, payload, format="json")

    def test_manager_raises_an_ask_for_their_own_society(self):
        response = self.ask(self.manager_client)
        self.assertEqual(response.status_code, 201, response.data)
        purchase = BulkPurchaseRequest.objects.get(title="Drip sets for 40 acres")
        self.assertEqual(purchase.cooperative, self.society)
        self.assertEqual(purchase.created_by, self.manager)
        self.assertEqual(purchase.status, BulkPurchaseRequest.Status.OPEN)
        self.assertEqual(response.data["cooperative_name"], "Kisan Input FPO")
        self.assertEqual(response.data["cooperative_state"], "Maharashtra")
        self.assertEqual(response.data["created_by_username"], "fpo_buy")
        self.assertEqual(response.data["status_display"], "Open for quotes")
        self.assertEqual(Decimal(response.data["quantity"]), Decimal("40.00"))
        # The society's approved members are told; the manager who raised it is not.
        self.assertEqual(
            Notification.objects.filter(user=self.member, category="order").count(), 1)
        self.assertEqual(
            Notification.objects.filter(user=self.manager, category="order").count(), 0)

    def test_a_manager_of_another_society_cannot_raise_an_ask(self):
        response = self.ask(self.rival_client)
        self.assertEqual(response.status_code, 403, response.data)
        self.assertIn("Only the manager of Kisan Input FPO", response.data["error"]["message"])
        self.assertFalse(BulkPurchaseRequest.objects.exists())

    def test_a_farmer_cannot_raise_an_ask(self):
        response = self.ask(self.member_client)
        self.assertEqual(response.status_code, 403, response.data)
        self.assertIn("FPO / Cooperative Manager", response.data["error"]["message"])
        self.assertFalse(BulkPurchaseRequest.objects.exists())

    def test_quantity_must_be_positive_and_needed_by_must_not_be_past(self):
        for bad in ("0", "-1.50"):
            response = self.ask(self.manager_client, quantity=bad)
            self.assertEqual(response.status_code, 400, response.data)
        response = self.ask(self.manager_client,
                            needed_by=(TODAY - timedelta(days=1)).isoformat())
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("needed_by", response.data["error"]["errors"])
        self.assertEqual(BulkPurchaseRequest.objects.count(), 0)

    def test_unknown_society_is_a_validation_error(self):
        response = self.ask(self.manager_client, cooperative=99999)
        self.assertEqual(response.status_code, 400, response.data)

    def test_reads_are_limited_to_the_people_inside_the_society(self):
        mine = make_purchase(self.society, self.manager)
        theirs = make_purchase(self.rival_society, self.rival)
        self.assertEqual([row["id"] for row in self.manager_client.get(PURCHASES).data["results"]],
                         [mine.id])
        self.assertEqual([row["id"] for row in self.member_client.get(PURCHASES).data["results"]],
                         [mine.id])
        self.assertEqual(self.stranger_client.get(PURCHASES).data["count"], 0)
        self.assertEqual(self.stranger_client.get(f"{PURCHASES}{mine.id}/").status_code, 404)
        self.assertEqual(self.stranger_client.get(f"{PURCHASES}{theirs.id}/").status_code, 404)
        self.assertEqual(self.admin_client.get(PURCHASES).data["count"], 2)
        # A pending request for the society does not count as being inside it.
        outsider = User.objects.create_user("wait_buy", "wb@example.com", "StrongPass!234")
        make_membership(self.society, outsider)
        self.assertEqual(client_for(outsider).get(PURCHASES).data["count"], 0)

    def test_close_is_a_real_transition(self):
        purchase = make_purchase(self.society, self.manager)
        response = self.manager_client.post(f"{PURCHASES}{purchase.id}/close/",
                                            format="json", data={})
        self.assertEqual(response.status_code, 200, response.data)
        purchase.refresh_from_db()
        self.assertEqual(purchase.status, BulkPurchaseRequest.Status.CLOSED)
        again = self.manager_client.post(f"{PURCHASES}{purchase.id}/close/",
                                         format="json", data={})
        self.assertEqual(again.status_code, 400, again.data)
        self.assertIn("from 'closed' to 'closed'", str(again.data["error"]["errors"]))

        cancelled = make_purchase(self.society, self.manager, title="Cancelled ask",
                                  status=BulkPurchaseRequest.Status.CANCELLED)
        response = self.manager_client.post(f"{PURCHASES}{cancelled.id}/close/",
                                            format="json", data={})
        self.assertEqual(response.status_code, 400, response.data)

    def test_quoted_then_closed(self):
        purchase = make_purchase(self.society, self.manager)
        response = self.manager_client.post(f"{PURCHASES}{purchase.id}/mark/",
                                            {"status": "quoted"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status_display"], "Supplier quotes received")
        response = self.manager_client.post(f"{PURCHASES}{purchase.id}/close/",
                                            format="json", data={})
        self.assertEqual(response.status_code, 200, response.data)

    def test_mark_rejects_illegal_targets(self):
        purchase = make_purchase(self.society, self.manager,
                                 status=BulkPurchaseRequest.Status.CLOSED)
        response = self.manager_client.post(f"{PURCHASES}{purchase.id}/mark/",
                                            {"status": "open"}, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        response = self.manager_client.post(f"{PURCHASES}{purchase.id}/mark/",
                                            {"status": "nonsense"}, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("Choose one of", str(response.data["error"]["errors"]))

    def test_a_member_cannot_close_an_ask(self):
        purchase = make_purchase(self.society, self.manager)
        response = self.member_client.post(f"{PURCHASES}{purchase.id}/close/",
                                           format="json", data={})
        self.assertEqual(response.status_code, 403, response.data)
        purchase.refresh_from_db()
        self.assertEqual(purchase.status, BulkPurchaseRequest.Status.OPEN)

    def test_filters_and_ordering(self):
        first = make_purchase(self.society, self.manager, title="Urea ask",
                              input_type=BulkPurchaseRequest.InputType.FERTILIZER,
                              quantity=Decimal("50.00"),
                              needed_by=TODAY + timedelta(days=5))
        second = make_purchase(self.society, self.manager, title="Seed ask",
                               input_type=BulkPurchaseRequest.InputType.SEED,
                               quantity=Decimal("9.00"),
                               needed_by=TODAY + timedelta(days=2),
                               status=BulkPurchaseRequest.Status.QUOTED)
        by_type = self.manager_client.get(PURCHASES, {"input_type": "seed"})
        self.assertEqual([row["id"] for row in by_type.data["results"]], [second.id])
        by_status = self.manager_client.get(PURCHASES, {"status": "open,quoted"})
        self.assertEqual({row["id"] for row in by_status.data["results"]},
                         {first.id, second.id})
        ordered = self.manager_client.get(PURCHASES, {"ordering": "-quantity"})
        self.assertEqual([row["id"] for row in ordered.data["results"]], [first.id, second.id])


class BulkSaleTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user("fpo_sell", "sell@example.com",
                                                "StrongPass!234")
        self.other_manager = User.objects.create_user("fpo_sell2", "sell2@example.com",
                                                      "StrongPass!234")
        self.member = User.objects.create_user("member_sell", "ms@example.com",
                                               "StrongPass!234")
        self.buyer = User.objects.create_user("buyer_one", "bo@example.com", "StrongPass!234")
        self.admin = User.objects.create_user("root_sell", "rs@example.com", "StrongPass!234",
                                              is_staff=True)
        grant_role(self.manager, Role.COOPERATIVE)
        grant_role(self.other_manager, Role.COOPERATIVE)
        self.society = make_society(self.manager, name="Gulab FPO", state="Rajasthan",
                                    district="Jaipur")
        self.other = make_society(self.other_manager, name="Dekhan FPO", state="Maharashtra",
                                  district="Wardha")
        make_membership(self.society, self.member, status=CooperativeMember.Status.APPROVED)
        self.manager_client = client_for(self.manager)
        self.member_client = client_for(self.member)
        self.buyer_client = client_for(self.buyer)
        self.admin_client = client_for(self.admin)

    def offer(self, client, **overrides):
        payload = {
            "cooperative": self.society.id, "crop_name": "Mustard seed",
            "quantity_tonnes": "25.00", "price_per_quintal": "5400.00",
            "available_from": (TODAY + timedelta(days=4)).isoformat(),
            "location": "Jaipur warehouse",
        }
        payload.update(overrides)
        return client.post(SALES, payload, format="json")

    def test_manager_publishes_for_their_own_society(self):
        response = self.offer(self.manager_client)
        self.assertEqual(response.status_code, 201, response.data)
        sale = BulkSaleListing.objects.get(crop_name="Mustard seed")
        self.assertEqual(sale.created_by, self.manager)
        self.assertEqual(sale.status, BulkSaleListing.Status.OPEN)
        self.assertEqual(response.data["state"], "Rajasthan")
        self.assertEqual(response.data["created_by_username"], "fpo_sell")
        self.assertEqual(response.data["status_display"], "Open")
        # No invented money total anywhere in the payload.
        self.assertNotIn("total_value", response.data)
        self.assertNotIn("sale_value", response.data)

    def test_only_that_society_s_manager_may_publish(self):
        # A cooperative manager, with the right workspace, trying to publish on behalf
        # of a society they do not run.
        rival = client_for(self.other_manager)
        response = self.offer(rival)
        self.assertEqual(response.status_code, 403, response.data)
        self.assertIn("Only the manager of Gulab FPO", response.data["error"]["message"])
        self.assertFalse(BulkSaleListing.objects.exists())

    def test_a_buyer_cannot_publish(self):
        response = self.offer(self.buyer_client)
        self.assertEqual(response.status_code, 403, response.data)

    def test_open_offer_is_public_and_closed_one_is_not(self):
        sale = make_sale(self.society, self.manager, crop_name="Onion",
                         quantity_tonnes=Decimal("30.00"))
        public = APIClient().get(SALES)
        self.assertEqual(public.status_code, 200)
        self.assertEqual([row["id"] for row in public.data["results"]], [sale.id])
        self.assertEqual(APIClient().get(f"{SALES}{sale.id}/").status_code, 200)

        self.manager_client.post(f"{SALES}{sale.id}/mark/", {"status": "closed"},
                                 format="json")
        after = APIClient().get(SALES)
        self.assertEqual(after.data["count"], 0)
        self.assertEqual(APIClient().get(f"{SALES}{sale.id}/").status_code, 404)
        # Inside the society the closed row is still readable; a stranger's status
        # filter cannot smuggle it out either.
        self.assertEqual(self.member_client.get(SALES).data["count"], 1)
        self.assertEqual(self.buyer_client.get(SALES, {"status": "closed"}).data["count"], 0)
        self.assertEqual(self.admin_client.get(SALES, {"status": "closed"}).data["count"], 1)

    def test_sale_transition_machine(self):
        sale = make_sale(self.society, self.manager)
        # open -> sold is not a legal jump.
        response = self.manager_client.post(f"{SALES}{sale.id}/mark/", {"status": "sold"},
                                            format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("from 'open' to 'sold'", str(response.data["error"]["errors"]))
        # open -> reserved -> sold
        reserved = self.manager_client.post(f"{SALES}{sale.id}/mark/", {"status": "reserved"},
                                            format="json")
        self.assertEqual(reserved.status_code, 200, reserved.data)
        # reserved -> open releases it again
        released = self.manager_client.post(f"{SALES}{sale.id}/mark/", {"status": "open"},
                                            format="json")
        self.assertEqual(released.status_code, 200, released.data)
        self.manager_client.post(f"{SALES}{sale.id}/mark/", {"status": "reserved"},
                                 format="json")
        sold = self.manager_client.post(f"{SALES}{sale.id}/mark/", {"status": "sold"},
                                        format="json")
        self.assertEqual(sold.status_code, 200, sold.data)
        sale.refresh_from_db()
        self.assertEqual(sale.status, BulkSaleListing.Status.SOLD)
        terminal = self.manager_client.post(f"{SALES}{sale.id}/mark/", {"status": "open"},
                                           format="json")
        self.assertEqual(terminal.status_code, 400, terminal.data)
        # Nothing but the status moved.
        self.assertEqual(sale.quantity_tonnes, Decimal("18.50"))
        self.assertEqual(sale.price_per_quintal, Decimal("2200.00"))

    def test_mark_requires_the_society_s_manager(self):
        sale = make_sale(self.society, self.manager)
        for client in (self.member_client, self.buyer_client):
            response = client.post(f"{SALES}{sale.id}/mark/", {"status": "reserved"},
                                   format="json")
            self.assertEqual(response.status_code, 403, response.data)
        with self.assertRaises(PermissionDenied):
            services.mark_bulk_sale(sale_id=sale.id, user=self.other_manager,
                                    status=BulkSaleListing.Status.RESERVED)

    def test_public_filters_state_crop_and_ordering(self):
        make_sale(self.society, self.manager, crop_name="Mustard seed",
                  quantity_tonnes=Decimal("4.00"))
        make_sale(self.other, self.other_manager, crop_name="Soybean",
                  quantity_tonnes=Decimal("9.00"))
        make_sale(self.other, self.other_manager, crop_name="Mustard hull",
                  quantity_tonnes=Decimal("2.00"),
                  status=BulkSaleListing.Status.RESERVED)

        rajasthan = APIClient().get(SALES, {"state": "rajasthan"})
        self.assertEqual([row["crop_name"] for row in rajasthan.data["results"]],
                         ["Mustard seed"])
        mustard = APIClient().get(SALES, {"crop": "mustard"})
        self.assertEqual(sorted(row["crop_name"] for row in mustard.data["results"]),
                         ["Mustard hull", "Mustard seed"])
        by_tonnes = APIClient().get(SALES, {"ordering": "-quantity_tonnes"})
        self.assertEqual([row["quantity_tonnes"] for row in by_tonnes.data["results"]],
                         ["9.00", "4.00", "2.00"])
        # An unknown ordering key falls back to newest first instead of erroring.
        fallback = APIClient().get(SALES, {"ordering": "internal_notes"})
        self.assertEqual(fallback.data["count"], 3)

    def test_offer_validation(self):
        for bad in ("0.00", "-3"):
            response = self.offer(self.manager_client, quantity_tonnes=bad)
            self.assertEqual(response.status_code, 400, response.data)
        response = self.offer(self.manager_client, price_per_quintal="0")
        self.assertEqual(response.status_code, 400, response.data)
        response = self.offer(self.manager_client, status="sold")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(BulkSaleListing.objects.get().status, BulkSaleListing.Status.OPEN)


class CooperativeDashboardTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user("fpo_dash", "dash@example.com",
                                                "StrongPass!234")
        self.rival = User.objects.create_user("fpo_dash2", "dash2@example.com",
                                              "StrongPass!234")
        self.farmer = User.objects.create_user("grower_dash", "gd@example.com",
                                               "StrongPass!234")
        grant_role(self.manager, Role.COOPERATIVE)
        grant_role(self.rival, Role.COOPERATIVE)
        self.society = make_society(self.manager, name="Dash FPO")
        self.rival_society = make_society(self.rival, name="Rival Dash FPO")

    def test_metric_contract_and_real_zeros(self):
        payload = build(self.manager, timezone.localdate())
        self.assertEqual([item["key"] for item in payload["metrics"]], [
            "societies", "members", "join_requests", "open_purchases", "tonnes_sought",
            "live_sales", "tonnes_for_sale", "reserved_tonnes", "unread_notifications",
        ])
        self.assertEqual([item["label"] for item in payload["metrics"]], [
            "Societies I manage", "Approved members", "Join requests to review",
            "Open bulk purchase asks", "Tonnes sought in open asks", "Bulk sales on offer",
            "Tonnes for sale", "Tonnes already reserved", "Unread notifications",
        ])
        metrics = metrics_of(payload)
        self.assertEqual(metrics["join_requests"]["hint"],
                         "approve them from the cooperative page")
        self.assertEqual(metrics["societies"]["value"], 1)  # the one made in setUp
        for key in ("members", "join_requests", "open_purchases", "live_sales",
                    "unread_notifications"):
            self.assertEqual(metrics[key]["value"], 0, key)
        for key in ("tonnes_sought", "tonnes_for_sale", "reserved_tonnes"):
            self.assertEqual(metrics[key]["value"], 0.0, key)
        self.assertEqual(payload["focus"], {"join_requests": [], "open_purchases": []})
        # A money metric would need a tonnes/quintal assumption, so it is not published.
        self.assertNotIn("sale_value", metrics)
        self.assertNotIn("est_sale_value", metrics)

    def test_a_manager_with_no_society_reads_real_zeros(self):
        fresh = User.objects.create_user("fpo_fresh", "fresh@example.com", "StrongPass!234")
        grant_role(fresh, Role.COOPERATIVE)
        payload = build(fresh, timezone.localdate())
        metrics = metrics_of(payload)
        self.assertEqual([item["value"] for item in payload["metrics"]],
                         [0, 0, 0, 0, 0.0, 0, 0.0, 0.0, 0])
        self.assertEqual(metrics["societies"]["value"], 0)
        self.assertEqual(payload["focus"], {"join_requests": [], "open_purchases": []})

    def test_unread_notifications_counts_the_manager_s_own_inbox(self):
        waiter = User.objects.create_user("notify_me", "nm@example.com", "StrongPass!234")
        services.request_membership(cooperative_id=self.society.id, farmer=waiter)
        services.request_membership(cooperative_id=self.rival_society.id, farmer=self.farmer)
        payload = build(self.manager, timezone.localdate())
        self.assertEqual(metrics_of(payload)["unread_notifications"]["value"],
                         Notification.objects.filter(user=self.manager, is_read=False).count())
        self.assertEqual(metrics_of(payload)["unread_notifications"]["value"], 1)

    def test_aggregates_cover_only_the_societies_the_caller_manages(self):
        for offset in range(3):
            waiter = User.objects.create_user(f"waiter_{offset}", f"w{offset}@example.com",
                                              "StrongPass!234")
            services.request_membership(cooperative_id=self.society.id, farmer=waiter,
                                        note=f"note {offset}")
        for offset in range(2):
            member = User.objects.create_user(f"member_{offset}", f"mm{offset}@example.com",
                                              "StrongPass!234")
            make_membership(self.society, member, status=CooperativeMember.Status.APPROVED)
        make_membership(self.rival_society, self.farmer,
                        status=CooperativeMember.Status.APPROVED)

        make_purchase(self.society, self.manager, title="Ask one", quantity=Decimal("12.50"))
        make_purchase(self.society, self.manager, title="Ask two", quantity=Decimal("7.50"))
        make_purchase(self.society, self.manager, title="Already closed",
                      quantity=Decimal("99.00"), status=BulkPurchaseRequest.Status.CLOSED)
        make_purchase(self.rival_society, self.rival, title="Their ask",
                      quantity=Decimal("500.00"))
        make_purchase(self.society, self.manager, title="Quoted ask",
                      quantity=Decimal("8.00"), status=BulkPurchaseRequest.Status.QUOTED)

        make_sale(self.society, self.manager, quantity_tonnes=Decimal("10.00"))
        make_sale(self.society, self.manager, quantity_tonnes=Decimal("6.25"),
                  status=BulkSaleListing.Status.RESERVED)
        make_sale(self.society, self.manager, quantity_tonnes=Decimal("40.00"),
                  status=BulkSaleListing.Status.SOLD)
        make_sale(self.society, self.manager, quantity_tonnes=Decimal("1.00"),
                  status=BulkSaleListing.Status.CLOSED)
        make_sale(self.rival_society, self.rival, quantity_tonnes=Decimal("77.00"))

        payload = build(self.manager, timezone.localdate())
        metrics = metrics_of(payload)
        self.assertEqual(metrics["societies"]["value"], 1)
        self.assertEqual(metrics["members"]["value"], 2)
        self.assertEqual(metrics["join_requests"]["value"], 3)
        self.assertEqual(metrics["open_purchases"]["value"], 2)
        self.assertEqual(metrics["tonnes_sought"]["value"], 20.0)  # 12.50 + 7.50
        self.assertEqual(metrics["live_sales"]["value"], 2)
        self.assertEqual(metrics["tonnes_for_sale"]["value"], 16.25)  # 10.00 + 6.25
        self.assertEqual(metrics["reserved_tonnes"]["value"], 6.25)

        focus = payload["focus"]
        self.assertEqual(set(focus["join_requests"][0]), {"id", "farmer", "cooperative",
                                                         "note", "created_at"})
        self.assertEqual(len(focus["join_requests"]), 3)
        self.assertEqual(focus["join_requests"][0]["cooperative"], "Dash FPO")
        self.assertEqual(focus["join_requests"][0]["note"], "note 0")
        self.assertEqual(set(focus["open_purchases"][0]), {"id", "title", "input_type",
                                                          "quantity", "unit", "cooperative",
                                                          "needed_by"})
        self.assertEqual(len(focus["open_purchases"]), 2)
        self.assertEqual(sorted(row["quantity"] for row in focus["open_purchases"]),
                         [7.5, 12.5])
        self.assertTrue(all(row["cooperative"] == "Dash FPO"
                            for row in focus["open_purchases"]))

    def test_focus_lists_are_cut_to_five_and_ordered_by_waiting(self):
        # Join requests surface oldest first (the one waiting longest), asks by the date
        # the society needs the inputs in.
        for offset in range(7):
            waiter = User.objects.create_user(f"queue_{offset}", f"q{offset}@example.com",
                                              "StrongPass!234")
            services.request_membership(cooperative_id=self.society.id, farmer=waiter,
                                        note=f"request {offset}")
        for offset in range(6):
            make_purchase(self.society, self.manager, title=f"Ask {offset}",
                          quantity=Decimal(f"{offset + 1}.00"),
                          needed_by=timezone.localdate() + timedelta(days=offset + 1))
        payload = build(self.manager, timezone.localdate())
        self.assertEqual(len(payload["focus"]["join_requests"]), 5)
        self.assertEqual([row["note"] for row in payload["focus"]["join_requests"]],
                         [f"request {offset}" for offset in range(5)])
        self.assertEqual(len(payload["focus"]["open_purchases"]), 5)
        self.assertEqual([row["needed_by"] for row in payload["focus"]["open_purchases"]],
                         sorted(row["needed_by"] for row in payload["focus"]["open_purchases"]))

    def test_a_non_manager_gets_zeros_for_everything(self):
        make_purchase(self.rival_society, self.rival)
        outsider = User.objects.create_user("fpo_none", "none@example.com", "StrongPass!234")
        grant_role(outsider, Role.COOPERATIVE)
        payload = build(outsider, timezone.localdate())
        self.assertTrue(all(item["value"] == 0 for item in payload["metrics"]),
                        payload["metrics"])

    def test_builder_is_registered_for_the_cooperative_workspace(self):
        from dashboards.registry import BUILDERS
        from dashboards.services import build_dashboard

        self.assertIs(BUILDERS.get(Role.COOPERATIVE), build)
        payload = build_dashboard(self.manager, Role.COOPERATIVE)
        self.assertEqual(payload["role"], Role.COOPERATIVE)
        self.assertEqual(payload["role_label"], "FPO / Cooperative Manager")
        self.assertEqual(payload["source"], "this installation's SQLite database")
        self.assertEqual(metrics_of(payload)["societies"]["value"], 1)

    def test_dashboard_endpoint_refuses_a_workspace_the_caller_does_not_hold(self):
        response = client_for(self.farmer).get("/api/v1/dashboard/", {"role": "cooperative"})
        self.assertEqual(response.status_code, 403, response.data)
        self.assertIn("cooperative", response.data["error"]["message"])
        ok = client_for(self.manager).get("/api/v1/dashboard/", {"role": "cooperative"})
        self.assertEqual(ok.status_code, 200, ok.data)
        self.assertEqual(ok.data["metrics"][0]["key"], "societies")
