"""Workspace permission matrix for the five AgriSathi dashboards.

Hiding a sidebar item in React is presentation only. These tests are the proof that
Django itself answers 403/400, so a signed-in farmer cannot read platform-wide admin
numbers or claim an expert queue just by editing a URL or the request body.
"""
from datetime import timedelta
from decimal import Decimal

from accounts.models import Role
from accounts.services import grant_role, revoke_role, workspace_for
from consultations.models import ConsultationRequest
from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from marketplace.models import ProduceListing
from notifications.models import Notification
from rest_framework.test import APIClient

PASSWORD = "StrongPass!234"


def api_client(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


def make_user(username, roles=(), *, drop_farmer=False):
    user = User.objects.create_user(username, f"{username}@example.com", PASSWORD)
    for role in roles:
        grant_role(user, role)
    if drop_farmer:
        revoke_role(user, Role.FARMER)
    return user


def pure_buyer():
    """A buyer with no farm workspace at all - the strictest case for the gates."""
    return make_user("wholesale", [Role.BUYER], drop_farmer=True)


class WriteGateTests(TestCase):
    def setUp(self):
        self.farmer = make_user("grower")
        self.buyer = pure_buyer()
        self.provider = make_user("tractorwallah", [Role.EQUIPMENT], drop_farmer=True)
        self.expert = make_user("agronomist", [Role.EXPERT], drop_farmer=True)
        self.listing = ProduceListing.objects.create(
            seller=self.farmer, crop_name="Onion", quantity=Decimal("100.00"),
            unit=ProduceListing.Unit.QUINTAL, price_per_unit=Decimal("1500.00"),
            location="Indore", state="Madhya Pradesh",
        )

    def test_only_providers_list_machinery(self):
        payload = {
            "name": "Mahindra 575", "category": "tractor",
            "rental_price_per_day": "1200.00", "location": "Nasik", "state": "Maharashtra",
        }
        for user in (self.farmer, self.buyer, self.expert):
            res = api_client(user).post("/api/v1/equipment/", payload, format="json")
            self.assertEqual(res.status_code, 403, (user.username, res.data))
        res = api_client(self.provider).post("/api/v1/equipment/", payload, format="json")
        self.assertEqual(res.status_code, 201, res.data)

    def test_only_buyers_raise_purchase_orders(self):
        payload = {"listing": self.listing.id, "quantity": "10.00"}
        for user in (self.farmer, self.provider, self.expert):
            res = api_client(user).post("/api/v1/orders/", payload, format="json")
            self.assertEqual(res.status_code, 403, (user.username, res.data))
        res = api_client(self.buyer).post("/api/v1/orders/", payload, format="json")
        self.assertEqual(res.status_code, 201, res.data)

    def test_only_sellers_list_produce(self):
        payload = {
            "crop_name": "Wheat", "quantity": "50.00", "unit": ProduceListing.Unit.QUINTAL,
            "price_per_unit": "2600.00", "location": "Ujjain", "state": "Madhya Pradesh",
        }
        res = api_client(self.buyer).post("/api/v1/marketplace/listings/", payload, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        res = api_client(self.farmer).post("/api/v1/marketplace/listings/", payload, format="json")
        self.assertEqual(res.status_code, 201, res.data)

    def test_farm_records_are_farmer_only(self):
        payload = {
            "name": "River plot", "location": "Vidisha", "area": "4.500",
            "area_unit": "acre", "soil_type": "loamy", "irrigation_method": "borewell",
        }
        res = api_client(self.buyer).post("/api/v1/farms/", payload, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        res = api_client(self.farmer).post("/api/v1/farms/", payload, format="json")
        self.assertEqual(res.status_code, 201, res.data)

    def test_only_verified_experts_publish_articles(self):
        payload = {
            "title": "Managing thrips in onion during winter",
            "body_markdown": "Scout the crop twice a week and spray in the evening.",
            "category": "pest_management",
        }
        res = api_client(self.farmer).post("/api/v1/learning/articles/", payload, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        res = api_client(self.expert).post("/api/v1/learning/articles/", payload, format="json")
        self.assertEqual(res.status_code, 201, res.data)

    def test_unapproved_expert_grant_stays_closed(self):
        pending = User.objects.create_user("wannabe", "w@example.com", PASSWORD)
        grant_role(pending, Role.EXPERT, is_approved=False)
        res = api_client(pending).get("/api/v1/consultations/queue/")
        self.assertEqual(res.status_code, 403, res.data)
        self.assertIn("Agricultural Expert", res.data["error"]["message"])


class AdminSurfaceTests(TestCase):
    def setUp(self):
        self.farmer = make_user("grower")
        self.admin = make_user("platform_admin", [Role.ADMIN])

    def test_platform_overview_is_admin_only(self):
        res = api_client(self.farmer).get("/api/v1/platform/overview/")
        self.assertEqual(res.status_code, 403, res.data)
        res = api_client(self.admin).get("/api/v1/platform/overview/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["role"], Role.ADMIN)
        self.assertTrue(res.data["metrics"])

    def test_consultation_all_endpoint_is_admin_only(self):
        ConsultationRequest.objects.create(
            farmer=self.farmer, topic="Yellowing cotton leaves",
            description="Two acres, black soil, leaves curling since the last rain.",
            preferred_date=timezone.localdate(),
        )
        res = api_client(self.farmer).get("/api/v1/consultations/all/")
        self.assertEqual(res.status_code, 403, res.data)
        res = api_client(self.admin).get("/api/v1/consultations/all/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["count"], 1)

    def test_admin_grant_keeps_the_django_staff_flag_in_step(self):
        self.assertTrue(self.admin.is_staff)
        revoke_role(self.admin, Role.ADMIN)
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_staff)


class WorkspacePayloadTests(TestCase):
    def setUp(self):
        self.farmer = make_user("grower")
        self.buyer = pure_buyer()

    def test_dashboard_defaults_to_the_active_workspace(self):
        res = api_client(self.farmer).get("/api/v1/dashboard/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["role"], Role.FARMER)
        self.assertIn("farmer", res.data["held_roles"])
        self.assertTrue(all({"key", "label", "value"} <= set(m) for m in res.data["metrics"]))

    def test_asking_for_another_roles_dashboard_is_refused(self):
        res = api_client(self.farmer).get("/api/v1/dashboard/", {"role": "admin"})
        self.assertEqual(res.status_code, 403, res.data)
        self.assertEqual(res.data["error"]["code"], "workspace_not_granted")

    def test_unknown_workspace_is_a_validation_error(self):
        res = api_client(self.farmer).get("/api/v1/dashboard/", {"role": "wizard"})
        self.assertEqual(res.status_code, 400, res.data)
        self.assertEqual(res.data["error"]["code"], "unknown_workspace")

    def test_pure_buyer_gets_buyer_numbers(self):
        res = api_client(self.buyer).get("/api/v1/dashboard/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["role"], Role.BUYER)
        self.assertEqual(res.data["held_roles"], [Role.BUYER])
        self.assertEqual(workspace_for(self.buyer), Role.BUYER)


class WorkspaceSwitchTests(TestCase):
    def setUp(self):
        self.farmer = make_user("grower")

    def test_switching_to_a_granted_workspace_persists(self):
        grant_role(self.farmer, Role.BUYER)
        res = api_client(self.farmer).post("/api/v1/auth/workspace/", {"role": "buyer"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["workspace"], Role.BUYER)
        self.assertEqual(res.data["user"]["workspace"], Role.BUYER)
        self.farmer.profile.refresh_from_db()
        self.assertEqual(self.farmer.profile.active_role, Role.BUYER)

    def test_switching_to_an_ungranted_workspace_is_refused(self):
        res = api_client(self.farmer).post("/api/v1/auth/workspace/", {"role": "admin"}, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        self.assertEqual(res.data["error"]["code"], "workspace_not_granted")
        self.farmer.profile.refresh_from_db()
        self.assertEqual(self.farmer.profile.active_role, Role.FARMER)

    def test_me_lists_grants_including_pending_verification(self):
        grant_role(self.farmer, Role.EXPERT, is_approved=False)
        res = api_client(self.farmer).get("/api/v1/auth/me/")
        self.assertEqual(res.status_code, 200, res.data)
        grants = {row["role"]: row["is_approved"] for row in res.data["roles"]}
        self.assertTrue(grants[Role.FARMER])
        self.assertFalse(grants[Role.EXPERT])
        self.assertEqual(res.data["workspace"], Role.FARMER)


class RegistrationRoleTests(TestCase):
    def anon(self):
        return APIClient()

    def payload(self, role, username):
        return {
            "username": username, "email": f"{username}@example.com",
            "password": PASSWORD, "password_confirm": PASSWORD, "role": role,
        }

    def test_self_service_roles_are_accepted(self):
        for role, username in ((Role.FARMER, "new_farmer"), (Role.BUYER, "new_buyer"),
                               (Role.EQUIPMENT, "new_provider")):
            res = self.anon().post("/api/v1/auth/register/", self.payload(role, username), format="json")
            self.assertEqual(res.status_code, 201, res.data)
            self.assertEqual(res.data["user"]["workspace"], role)

    def test_privileged_roles_are_rejected_at_registration(self):
        for role in (Role.EXPERT, Role.ADMIN):
            res = self.anon().post("/api/v1/auth/register/", self.payload(role, f"try_{role}"), format="json")
            self.assertEqual(res.status_code, 400, res.data)
            self.assertFalse(User.objects.filter(username=f"try_{role}").exists())

    def test_buyer_registration_still_keeps_the_base_farmer_workspace(self):
        res = self.anon().post("/api/v1/auth/register/", self.payload(Role.BUYER, "multi"), format="json")
        self.assertEqual(res.status_code, 201, res.data)
        user = User.objects.get(username="multi")
        self.assertEqual(
            sorted(user.role_grants.values_list("role", flat=True)),
            [Role.BUYER, Role.FARMER],
        )
        self.assertEqual(workspace_for(user), Role.BUYER)


class ExpertQueueFlowTests(TestCase):
    def setUp(self):
        self.farmer = make_user("grower")
        self.expert = make_user("agronomist", [Role.EXPERT], drop_farmer=True)
        self.colleague = make_user("second_expert", [Role.EXPERT], drop_farmer=True)
        self.request = ConsultationRequest.objects.create(
            farmer=self.farmer, topic="Bollworm pressure in cotton",
            description="Six acres, eggs visible on the underside of leaves after the last rain.",
            preferred_date=timezone.localdate(),
        )

    def test_queue_is_expert_only(self):
        res = api_client(self.farmer).get("/api/v1/consultations/queue/")
        self.assertEqual(res.status_code, 403, res.data)

    def test_queue_shows_unclaimed_and_own_rows_only(self):
        mine = ConsultationRequest.objects.create(
            farmer=self.farmer, topic="Rust in wheat",
            description="Orange pustules on the flag leaf in the low block.",
            preferred_date=timezone.localdate(), assigned_to=self.expert,
        )
        claimed_by_other = ConsultationRequest.objects.create(
            farmer=self.farmer, topic="Aphids on okra",
            description="Sticky honeydew and curling shoots on two rows.",
            preferred_date=timezone.localdate(), assigned_to=self.colleague,
        )
        res = api_client(self.expert).get("/api/v1/consultations/queue/")
        self.assertEqual(res.status_code, 200, res.data)
        ids = {row["id"] for row in res.data["results"]}
        self.assertIn(self.request.id, ids)
        self.assertIn(mine.id, ids)
        self.assertNotIn(claimed_by_other.id, ids)

    def test_claim_then_respond_notifies_the_farmer(self):
        res = api_client(self.expert).post(f"/api/v1/consultations/{self.request.id}/claim/")
        self.assertEqual(res.status_code, 200, res.data)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, ConsultationRequest.Status.ASSIGNED)
        self.assertEqual(self.request.assigned_to, self.expert)

        res = api_client(self.colleague).post(
            f"/api/v1/consultations/{self.request.id}/respond/",
            {"feedback": "Install pheromone traps and spray at threshold.", "status": "completed"},
            format="json",
        )
        self.assertEqual(res.status_code, 403, res.data)

        res = api_client(self.expert).post(
            f"/api/v1/consultations/{self.request.id}/respond/",
            {"feedback": "short", "status": "completed"}, format="json",
        )
        self.assertEqual(res.status_code, 400, res.data)

        Notification.objects.all().delete()
        res = api_client(self.expert).post(
            f"/api/v1/consultations/{self.request.id}/respond/",
            {
                "feedback": "Install five pheromone traps per acre and spray only at threshold.",
                "status": "completed",
            },
            format="json",
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, ConsultationRequest.Status.COMPLETED)
        self.assertTrue(
            Notification.objects.filter(
                user=self.farmer, title="Consultation update: completed"
            ).exists()
        )

    def test_second_claim_of_a_taken_request_is_rejected(self):
        self.request.assigned_to = self.colleague
        self.request.status = ConsultationRequest.Status.ASSIGNED
        self.request.save(update_fields=["assigned_to", "status"])
        res = api_client(self.expert).post(f"/api/v1/consultations/{self.request.id}/claim/")
        self.assertEqual(res.status_code, 400, res.data)
        self.request.refresh_from_db()
        self.assertEqual(self.request.assigned_to, self.colleague)

    def test_farmer_creates_request_but_cannot_close_it(self):
        res = api_client(self.farmer).post(
            "/api/v1/consultations/",
            {
                "topic": "Nitrogen split for maize",
                "description": "Four acres, irrigated, and the leaves are pale at knee high.",
                "preferred_date": (timezone.localdate() + timedelta(days=2)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201, res.data)
        url = f"/api/v1/consultations/{res.data['id']}/"
        res = api_client(self.farmer).patch(
            url,
            {"status": "completed", "expert_feedback": "Do this and that, in enough characters."},
            format="json",
        )
        # status/assigned_expert/expert_feedback are staff-only serializer fields, so a
        # farmer sending them changes nothing rather than writing their own verdict.
        self.assertEqual(res.status_code, 200, res.data)
        row = ConsultationRequest.objects.get(pk=res.data["id"])
        self.assertEqual(row.status, ConsultationRequest.Status.REQUESTED)
        self.assertEqual(row.expert_feedback, "")
        self.assertEqual(row.assigned_to, None)
        res = api_client(self.expert).patch(
            url, {"status": "completed", "expert_feedback": "Not mine to close."}, format="json"
        )
        # An expert reaches requests through queue/claim/respond, not the farmer-scoped
        # detail endpoint, so an unclaimed row is simply not theirs to see.
        self.assertEqual(res.status_code, 404, res.data)
