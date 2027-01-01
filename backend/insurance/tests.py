"""Crop insurance tests.

Three ideas drive everything below:

* **Django decides, not React.** A farmer may only file/withdraw their own claim; putting it
  under review, settling, declining and closing are administrator moves. A foreign id is a 404
  (the row is filtered out of the queryset before the view sees it), and an account without the
  Farmer workspace is refused with the `workspace_not_granted` envelope whatever React rendered.
* **Nothing is invented.** Statuses move only along `CLAIM_TRANSITIONS`; a settle needs a typed
  amount greater than zero; a decline needs the insurer's reason; every move writes one
  `ClaimEvent`; the summary's settled value and average days-to-decision are `null` with a reason
  when there is genuinely nothing to sum or average over.
* **Evidence stays private and bounded.** Uploads land under the owner's claim, are readable only
  through the authenticated API, are capped at 10 MB, and only the uploader (or an administrator)
  may delete them.
"""
import tempfile
from datetime import timedelta
from decimal import Decimal
from itertools import count

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.test import APIClient

from accounts.models import Role
from accounts.services import grant_role, revoke_role
from core.factories import make_user
from farms.models import Farm
from insurance import services
from insurance.models import (ClaimDocument, ClaimEvent, InsuranceClaim, InsurancePolicy)
from notifications.models import Notification

POLICIES = "/api/v1/insurance/policies/"
CLAIMS = "/api/v1/insurance/claims/"
DOCUMENTS = "/api/v1/insurance/claim-documents/"
SUMMARY = "/api/v1/insurance/summary/"

TODAY = timezone.localdate()
_policy_seq = count(1)


# ------------------------------------------------------------------- factories


def make_farmer(username):
    """A plain account; the post_save hook already granted an approved Farmer workspace."""
    return make_user(username)


def make_admin(username="ins_admin"):
    return make_user(username, is_staff=True)


def make_buyer(username):
    """A 'pure buyer' with no Farmer grant - the workspace gate must refuse them."""
    buyer = make_user(username)
    revoke_role(buyer, Role.FARMER)
    grant_role(buyer, Role.BUYER)
    return buyer


def make_policy(farmer, **overrides):
    defaults = dict(
        farmer=farmer, scheme_name="PMFBY Kharif", insurer_name="New India Assurance",
        policy_number=f"POL-{farmer.pk}-{next(_policy_seq)}", crop_name="Onion",
        cover_type=InsurancePolicy.CoverType.AREA_BASED,
        insured_area=Decimal("2.500"), area_unit=InsurancePolicy.AreaUnit.ACRE,
        sum_insured=Decimal("50000.00"), premium=Decimal("1500.00"),
        start_date=TODAY - timedelta(days=30), end_date=TODAY + timedelta(days=300),
        status=InsurancePolicy.Status.ACTIVE,
    )
    defaults.update(overrides)
    return InsurancePolicy.objects.create(**defaults)


def open_claim(farmer, policy, **overrides):
    """A real draft claim created through the service (so its opening event exists)."""
    defaults = dict(
        loss_type=InsuranceClaim.LossType.FLOOD, event_date=TODAY,
        estimated_loss=Decimal("50000.00"), description="Flood swept the lower plot.",
    )
    defaults.update(overrides)
    loss_type = defaults.pop("loss_type")
    event_date = defaults.pop("event_date")
    estimated_loss = defaults.pop("estimated_loss")
    description = defaults.pop("description")
    return services.create_claim(farmer=farmer, policy=policy, loss_type=loss_type,
                                 event_date=event_date, estimated_loss=estimated_loss,
                                 description=description, **defaults)


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def to_draft_through_settled(farmer, admin, policy):
    """Drive a real claim to SETTLED so aggregate figures come from genuine stamps."""
    claim = open_claim(farmer, policy)
    services.submit_claim(claim.pk, farmer)
    services.request_review(claim.pk, admin)
    return services.settle_claim(claim.pk, admin, settlement_amount=Decimal("40000.00"),
                                 note="Insurer letter dated this week")


def claim_payload(policy, **overrides):
    body = dict(policy=policy.pk, loss_type=InsuranceClaim.LossType.HAIL,
                event_date=str(TODAY), estimated_loss="25000.00",
                description="Hail tore the canopy.")
    body.update(overrides)
    return body


def doc(name="photo.jpg", content=b"fake image bytes", label="Field photo"):
    return {"file": SimpleUploadedFile(name, content, content_type="image/jpeg"),
            "label": label}


# ------------------------------------------------------------------- model rules


class PolicyDerivedFieldTests(TestCase):
    def setUp(self):
        self.farmer = make_farmer("derive_farmer")

    def test_cover_far_off_is_not_renewal_due(self):
        policy = make_policy(self.farmer, end_date=TODAY + timedelta(days=200))
        self.assertFalse(policy.renewal_due)
        self.assertGreater(policy.days_to_end, 45)

    def test_cover_inside_window_is_renewal_due(self):
        policy = make_policy(self.farmer, end_date=TODAY + timedelta(days=10))
        self.assertTrue(policy.renewal_due)

    def test_cover_already_past_is_renewal_due(self):
        policy = make_policy(self.farmer, end_date=TODAY - timedelta(days=3))
        self.assertTrue(policy.renewal_due)
        self.assertLess(policy.days_to_end, 0)

    def test_closed_policy_is_never_renewal_due_whatever_the_dates(self):
        policy = make_policy(self.farmer, end_date=TODAY - timedelta(days=3),
                             status=InsurancePolicy.Status.CLOSED)
        self.assertFalse(policy.renewal_due)

    def test_renewal_window_is_45_days(self):
        self.assertEqual(services.RENEWAL_WINDOW_DAYS, 45)


class ClaimDerivedFieldTests(TestCase):
    def setUp(self):
        self.farmer = make_farmer("claim_derive")
        self.policy = make_policy(self.farmer)

    def test_draft_is_not_open(self):
        claim = open_claim(self.farmer, self.policy)
        self.assertFalse(claim.is_open)
        self.assertIsNone(claim.days_to_decision)

    def test_submitted_and_under_review_are_open(self):
        claim = open_claim(self.farmer, self.policy)
        services.submit_claim(claim.pk, self.farmer)
        claim.refresh_from_db()
        self.assertTrue(claim.is_open)
        admin = make_admin()
        services.request_review(claim.pk, admin)
        claim.refresh_from_db()
        self.assertTrue(claim.is_open)
        self.assertIsNone(claim.days_to_decision)  # decided_at still unset

    def test_settled_claim_reports_days_between_stamps(self):
        admin = make_admin()
        claim = to_draft_through_settled(self.farmer, admin, self.policy)
        claim.refresh_from_db()
        self.assertEqual(claim.status, InsuranceClaim.Status.SETTLED)
        self.assertFalse(claim.is_open)
        # Both stamps came from the same test clock, so the gap is zero whole days.
        self.assertEqual(claim.days_to_decision, 0)


# ------------------------------------------------------------------- policy API


class PolicyApiTests(TestCase):
    def setUp(self):
        self.farmer = make_farmer("pol_farmer")
        self.other = make_farmer("pol_other")
        self.admin = make_admin()
        self.buyer = make_buyer("pol_buyer")
        self.client = client_for(self.farmer)

    def create(self, client, **overrides):
        body = dict(scheme_name="PMFBY", insurer_name="ICICI Lombard",
                    policy_number="NEW-1", crop_name="Cotton", cover_type="area_based",
                    insured_area="3.000", area_unit="acre", sum_insured="60000.00",
                    premium="1800.00", start_date=str(TODAY - timedelta(days=5)),
                    end_date=str(TODAY + timedelta(days=200)))
        body.update(overrides)
        return client.post(POLICIES, body, format="json")

    def test_unauthenticated_list_is_401(self):
        self.assertEqual(APIClient().get(POLICIES).status_code, 401)

    def test_pure_buyer_cannot_even_read_policies(self):
        res = client_for(self.buyer).get(POLICIES)
        self.assertEqual(res.status_code, 403, res.data)
        self.assertEqual(res.data["error"]["code"], "workspace_not_granted")

    def test_pure_buyer_write_is_403_workspace_not_granted(self):
        res = self.create(client_for(self.buyer))
        self.assertEqual(res.status_code, 403, res.data)
        self.assertEqual(res.data["error"]["code"], "workspace_not_granted")
        self.assertIn("Farmer workspace", res.data["error"]["message"])

    def test_farmer_create_is_owned_by_the_caller(self):
        res = self.create(self.client)
        self.assertEqual(res.status_code, 201, res.data)
        policy = InsurancePolicy.objects.get(policy_number="NEW-1")
        self.assertEqual(policy.farmer, self.farmer)
        self.assertEqual(res.data["farmer"], self.farmer.pk)
        self.assertEqual(res.data["farmer_name"], "pol_farmer")
        self.assertTrue(res.data["can_manage"])
        self.assertEqual(res.data["claim_count"], 0)

    def test_farmer_cannot_forge_the_owner_field(self):
        res = self.create(self.client, farmer=self.other.pk)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(InsurancePolicy.objects.get(policy_number="NEW-1").farmer, self.farmer)

    def test_duplicate_policy_number_for_same_farmer_is_rejected(self):
        self.create(self.client)
        res = self.create(self.client)
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("policy_number", res.data["error"]["errors"])
        self.assertEqual(InsurancePolicy.objects.count(), 1)

    def test_same_policy_number_for_different_farmer_is_allowed(self):
        self.create(self.client)
        res = self.create(client_for(self.other), policy_number="NEW-1")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(InsurancePolicy.objects.count(), 2)

    def test_end_before_start_is_rejected(self):
        res = self.create(self.client, start_date=str(TODAY), end_date=str(TODAY - timedelta(days=1)))
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("end_date", res.data["error"]["errors"])

    def test_negative_amount_is_rejected(self):
        res = self.create(self.client, premium="-5")
        self.assertEqual(res.status_code, 400, res.data)

    def test_link_somebody_elses_farm_is_rejected(self):
        foreign = Farm.objects.create(owner=self.other, name="Their plot", location="Nasik",
                                      area=Decimal("1.000"))
        res = self.create(self.client, farm=foreign.pk)
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("farm", res.data["error"]["errors"])

    def test_link_own_farm_is_accepted(self):
        mine = Farm.objects.create(owner=self.farmer, name="My plot", location="Nasik",
                                   area=Decimal("1.000"))
        res = self.create(self.client, farm=mine.pk)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["farm_name"], "My plot")

    def test_list_is_scoped_to_the_caller(self):
        make_policy(self.farmer, policy_number="MINE")
        make_policy(self.other, policy_number="THEIRS")
        res = self.client.get(POLICIES)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["policy_number"], "MINE")

    def test_admin_sees_every_policy(self):
        make_policy(self.farmer, policy_number="A")
        make_policy(self.other, policy_number="B")
        res = client_for(self.admin).get(POLICIES)
        self.assertEqual(res.data["count"], 2)
        self.assertEqual(res.data["results"][0]["can_manage"], True)

    def test_cross_tenant_policy_read_is_404(self):
        foreign = make_policy(self.other)
        res = self.client.get(f"{POLICIES}{foreign.pk}/")
        self.assertEqual(res.status_code, 404)

    def test_cross_tenant_patch_is_404_and_leaves_the_row(self):
        foreign = make_policy(self.other)
        res = self.client.patch(f"{POLICIES}{foreign.pk}/", {"crop_name": "Soybean"},
                                format="json")
        self.assertEqual(res.status_code, 404)
        foreign.refresh_from_db()
        self.assertEqual(foreign.crop_name, "Onion")

    def test_owner_can_patch_a_policy(self):
        policy = make_policy(self.farmer)
        res = self.client.patch(f"{POLICIES}{policy.pk}/", {"crop_name": "Soybean"},
                                format="json")
        self.assertEqual(res.status_code, 200, res.data)
        policy.refresh_from_db()
        self.assertEqual(policy.crop_name, "Soybean")

    def test_status_is_writable_from_the_body_on_a_policy(self):
        policy = make_policy(self.farmer)
        res = self.client.patch(f"{POLICIES}{policy.pk}/",
                                {"status": InsurancePolicy.Status.LAPSED}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        policy.refresh_from_db()
        self.assertEqual(policy.status, InsurancePolicy.Status.LAPSED)

    def test_renewal_due_filter_matches_derived_window(self):
        soon = make_policy(self.farmer, policy_number="SOON", end_date=TODAY + timedelta(days=5))
        make_policy(self.farmer, policy_number="LATER", end_date=TODAY + timedelta(days=300))
        res = self.client.get(POLICIES, {"renewal_due": "true"})
        self.assertEqual([row["policy_number"] for row in res.data["results"]], ["SOON"])
        self.assertTrue(soon.renewal_due)

    def test_search_and_status_filters(self):
        make_policy(self.farmer, policy_number="Z-100", crop_name="Groundnut")
        make_policy(self.farmer, policy_number="Z-200", status=InsurancePolicy.Status.LAPSED)
        self.assertEqual(client_for(self.farmer).get(POLICIES, {"search": "groundnut"}
                                                     ).data["count"], 1)
        self.assertEqual(client_for(self.farmer).get(POLICIES, {"status": "lapsed"}
                                                     ).data["count"], 1)

    def test_delete_removes_the_policy(self):
        policy = make_policy(self.farmer)
        res = self.client.delete(f"{POLICIES}{policy.pk}/")
        self.assertEqual(res.status_code, 204)
        self.assertFalse(InsurancePolicy.objects.filter(pk=policy.pk).exists())

    def test_deleting_a_policy_cascades_to_claims_documents_and_history(self):
        policy = make_policy(self.farmer)
        claim = open_claim(self.farmer, policy)
        services.submit_claim(claim.pk, self.farmer)
        self.client.delete(f"{POLICIES}{policy.pk}/")
        self.assertEqual(InsuranceClaim.objects.count(), 0)
        self.assertEqual(ClaimEvent.objects.count(), 0)


# ---------------------------------------------------------------- claim service


class ClaimTransitionServiceTests(TestCase):
    def setUp(self):
        self.farmer = make_farmer("svc_farmer")
        self.neighbour = make_farmer("svc_neighbour")
        self.admin = make_admin()
        self.policy = make_policy(self.farmer)

    def test_happy_path_draft_to_closed(self):
        claim = open_claim(self.farmer, self.policy)
        claim = services.submit_claim(claim.pk, self.farmer)
        self.assertEqual(claim.status, InsuranceClaim.Status.SUBMITTED)
        self.assertIsNotNone(claim.submitted_at)
        claim = services.request_review(claim.pk, self.admin)
        self.assertEqual(claim.status, InsuranceClaim.Status.UNDER_REVIEW)
        claim = services.settle_claim(claim.pk, self.admin, settlement_amount=Decimal("9000.00"),
                                      note="Approved at 9k")
        self.assertEqual(claim.status, InsuranceClaim.Status.SETTLED)
        self.assertEqual(claim.settlement_amount, Decimal("9000.00"))
        self.assertIsNotNone(claim.decided_at)
        claim = services.close_claim(claim.pk, self.admin)
        self.assertEqual(claim.status, InsuranceClaim.Status.CLOSED)
        self.assertIsNotNone(claim.closed_at)

    def test_decline_path(self):
        claim = open_claim(self.farmer, self.policy)
        services.submit_claim(claim.pk, self.farmer)
        services.request_review(claim.pk, self.admin)
        claim = services.decline_claim(claim.pk, self.admin, note="Outside insured peril")
        self.assertEqual(claim.status, InsuranceClaim.Status.DECLINED)
        self.assertEqual(claim.decision_notes, "Outside insured peril")
        claim = services.close_claim(claim.pk, self.admin)
        self.assertEqual(claim.status, InsuranceClaim.Status.CLOSED)

    def test_withdraw_from_draft_and_from_submitted(self):
        a = open_claim(self.farmer, self.policy)
        self.assertEqual(services.withdraw_claim(a.pk, self.farmer).status,
                         InsuranceClaim.Status.WITHDRAWN)
        b = open_claim(self.farmer, self.policy)
        services.submit_claim(b.pk, self.farmer)
        self.assertEqual(services.withdraw_claim(b.pk, self.farmer, note="duplicate").status,
                         InsuranceClaim.Status.WITHDRAWN)

    def test_settled_or_declined_cannot_be_withdrawn(self):
        for status in (InsuranceClaim.Status.SETTLED, InsuranceClaim.Status.DECLINED):
            claim = open_claim(self.farmer, self.policy)
            services.submit_claim(claim.pk, self.farmer)
            services.request_review(claim.pk, self.admin)
            if status == InsuranceClaim.Status.SETTLED:
                services.settle_claim(claim.pk, self.admin, settlement_amount=Decimal("1.00"))
            else:
                services.decline_claim(claim.pk, self.admin, note="no")
            claim.refresh_from_db()
            with self.assertRaises(ValidationError):
                services.withdraw_claim(claim.pk, self.farmer)

    def test_terminal_states_accept_no_further_move(self):
        withdrawn = open_claim(self.farmer, self.policy)
        services.withdraw_claim(withdrawn.pk, self.farmer)
        with self.assertRaises(ValidationError):
            services.submit_claim(withdrawn.pk, self.farmer)

        closed = open_claim(self.farmer, self.policy)
        services.submit_claim(closed.pk, self.farmer)
        services.request_review(closed.pk, self.admin)
        services.decline_claim(closed.pk, self.admin, note="no")
        services.close_claim(closed.pk, self.admin)
        for func in (services.submit_claim, services.withdraw_claim):
            with self.assertRaises(ValidationError):
                func(closed.pk, self.farmer)
        with self.assertRaises(ValidationError):
            services.close_claim(closed.pk, self.admin)

    def test_every_illegal_edge_is_refused(self):
        edges = [
            (InsuranceClaim.Status.DRAFT, InsuranceClaim.Status.UNDER_REVIEW),
            (InsuranceClaim.Status.DRAFT, InsuranceClaim.Status.SETTLED),
            (InsuranceClaim.Status.DRAFT, InsuranceClaim.Status.DECLINED),
            (InsuranceClaim.Status.DRAFT, InsuranceClaim.Status.CLOSED),
            (InsuranceClaim.Status.SUBMITTED, InsuranceClaim.Status.SETTLED),
            (InsuranceClaim.Status.SUBMITTED, InsuranceClaim.Status.DECLINED),
            (InsuranceClaim.Status.SUBMITTED, InsuranceClaim.Status.CLOSED),
            (InsuranceClaim.Status.UNDER_REVIEW, InsuranceClaim.Status.SUBMITTED),
            (InsuranceClaim.Status.UNDER_REVIEW, InsuranceClaim.Status.CLOSED),
            (InsuranceClaim.Status.SETTLED, InsuranceClaim.Status.DECLINED),
            (InsuranceClaim.Status.DECLINED, InsuranceClaim.Status.SETTLED),
        ]
        for from_status, to_status in edges:
            claim = open_claim(self.farmer, self.policy)
            self._force_status(claim, from_status)
            with self.assertRaises(ValidationError,
                                   msg=f"{from_status} -> {to_status} must be illegal"):
                services._move(claim.pk, self.admin, to_status, note="x", admin=True)

    def _force_status(self, claim, status):
        claim.status = status
        claim.save(update_fields=["status"])

    def test_settle_requires_a_positive_amount(self):
        claim = open_claim(self.farmer, self.policy)
        services.submit_claim(claim.pk, self.farmer)
        services.request_review(claim.pk, self.admin)
        with self.assertRaises(ValidationError):
            services.settle_claim(claim.pk, self.admin, settlement_amount=None)
        with self.assertRaises(ValidationError):
            services.settle_claim(claim.pk, self.admin, settlement_amount=Decimal("0.00"))
        claim.refresh_from_db()
        self.assertEqual(claim.status, InsuranceClaim.Status.UNDER_REVIEW)

    def test_decline_requires_a_reason(self):
        claim = open_claim(self.farmer, self.policy)
        services.submit_claim(claim.pk, self.farmer)
        services.request_review(claim.pk, self.admin)
        with self.assertRaises(ValidationError):
            services.decline_claim(claim.pk, self.admin, note="")
        claim.refresh_from_db()
        self.assertEqual(claim.status, InsuranceClaim.Status.UNDER_REVIEW)

    def test_farmer_cannot_make_an_administrator_move(self):
        claim = open_claim(self.farmer, self.policy)
        services.submit_claim(claim.pk, self.farmer)
        for func in (services.request_review, services.settle_claim, services.decline_claim,
                     services.close_claim):
            with self.assertRaises(PermissionDenied, msg=func.__name__):
                func(claim.pk, self.farmer)

    def test_admin_cannot_move_another_farmers_own_only_action(self):
        # An administrator standing in is allowed; a different farmer is not, but the viewset
        # 404s that id first. Directly, the owner-or-admin gate still refuses the stranger.
        claim = open_claim(self.farmer, self.policy)
        with self.assertRaises(PermissionDenied):
            services.submit_claim(claim.pk, self.neighbour)

    def test_a_farmers_own_filing_notifies_no_one(self):
        claim = open_claim(self.farmer, self.policy)
        services.submit_claim(claim.pk, self.farmer)
        self.assertEqual(Notification.objects.filter(user=self.farmer).count(), 0)

    def test_an_administrator_move_notifies_the_farmer(self):
        claim = open_claim(self.farmer, self.policy)
        services.submit_claim(claim.pk, self.farmer)
        services.request_review(claim.pk, self.admin)
        note = Notification.objects.filter(user=self.farmer).order_by("-created_at").first()
        self.assertIsNotNone(note)
        self.assertEqual(note.category, "task")
        self.assertEqual(note.link, services.CLAIM_LINK)
        self.assertIn("under review", note.title.lower())

    def test_each_move_writes_one_audit_event(self):
        claim = open_claim(self.farmer, self.policy)
        services.submit_claim(claim.pk, self.farmer)
        services.request_review(claim.pk, self.admin)
        services.settle_claim(claim.pk, self.admin, settlement_amount=Decimal("5.00"))
        events = list(claim.events.order_by("created_at", "id"))
        self.assertEqual([e.to_status for e in events],
                         [InsuranceClaim.Status.DRAFT, InsuranceClaim.Status.SUBMITTED,
                          InsuranceClaim.Status.UNDER_REVIEW, InsuranceClaim.Status.SETTLED])
        self.assertEqual(events[0].from_status, "")
        self.assertEqual(events[-1].actor, self.admin)


class ClaimCreationValidationTests(TestCase):
    def setUp(self):
        self.farmer = make_farmer("create_farmer")
        self.neighbour = make_farmer("create_neighbour")
        self.policy = make_policy(self.farmer)
        self.admin = make_admin()

    def test_loss_date_must_fall_inside_cover(self):
        with self.assertRaises(ValidationError):
            open_claim(self.farmer, self.policy, event_date=self.policy.start_date - timedelta(days=1))
        with self.assertRaises(ValidationError):
            open_claim(self.farmer, self.policy, event_date=self.policy.end_date + timedelta(days=1))

    def test_blank_description_is_rejected(self):
        with self.assertRaises(ValidationError):
            open_claim(self.farmer, self.policy, description="   ")

    def test_negative_loss_is_rejected(self):
        with self.assertRaises(ValidationError):
            open_claim(self.farmer, self.policy, estimated_loss=Decimal("-1"))

    def test_a_closed_policy_takes_no_new_claim(self):
        closed = make_policy(self.farmer, status=InsurancePolicy.Status.CLOSED)
        with self.assertRaises(ValidationError):
            open_claim(self.farmer, closed)

    def test_cannot_claim_on_another_farmers_policy(self):
        theirs = make_policy(self.neighbour)
        with self.assertRaises(ValidationError):
            open_claim(self.farmer, theirs)

    def test_admin_may_open_a_claim_for_a_farmer(self):
        claim = services.create_claim(farmer=self.admin, policy=self.policy,
                                      loss_type=InsuranceClaim.LossType.PEST, event_date=TODAY,
                                      estimated_loss=Decimal("10.00"), description="Bollworm.")
        self.assertEqual(claim.policy, self.policy)
        self.assertEqual(claim.farmer, self.admin)


# -------------------------------------------------------------------- claim API


class ClaimApiTests(TestCase):
    def setUp(self):
        self.farmer = make_farmer("api_farmer")
        self.other = make_farmer("api_other")
        self.admin = make_admin()
        self.buyer = make_buyer("api_buyer")
        self.client = client_for(self.farmer)
        self.policy = make_policy(self.farmer)

    def filed_claim(self):
        claim = open_claim(self.farmer, self.policy)
        services.submit_claim(claim.pk, self.farmer)
        return claim

    def test_unauthenticated_is_401(self):
        self.assertEqual(APIClient().get(CLAIMS).status_code, 401)

    def test_buyer_workspace_gate(self):
        res = client_for(self.buyer).get(CLAIMS)
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.data["error"]["code"], "workspace_not_granted")

    def test_create_draft_via_api(self):
        res = self.client.post(CLAIMS, claim_payload(self.policy), format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["status"], InsuranceClaim.Status.DRAFT)
        self.assertEqual(res.data["farmer"], self.farmer.pk)
        self.assertTrue(res.data["can_submit"])
        self.assertTrue(res.data["can_edit"])
        self.assertFalse(res.data["can_settle"])  # not an admin move for a farmer
        self.assertEqual(res.data["document_count"], 0)

    def test_create_requires_all_core_fields(self):
        body = claim_payload(self.policy)
        del body["description"]
        res = self.client.post(CLAIMS, body, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("description", res.data["error"]["errors"])

    def test_create_against_foreign_policy_is_rejected(self):
        theirs = make_policy(self.other)
        res = self.client.post(CLAIMS, claim_payload(theirs), format="json")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("policy", res.data["error"]["errors"])

    def test_submit_via_api(self):
        claim = open_claim(self.farmer, self.policy)
        res = self.client.post(f"{CLAIMS}{claim.pk}/submit/", {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], InsuranceClaim.Status.SUBMITTED)
        self.assertIsNotNone(res.data["submitted_at"])

    def test_farmer_cannot_perform_admin_action_via_api(self):
        claim = self.filed_claim()
        res = self.client.post(f"{CLAIMS}{claim.pk}/settle/",
                               {"settlement_amount": "1000.00"}, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        claim.refresh_from_db()
        self.assertEqual(claim.status, InsuranceClaim.Status.SUBMITTED)

    def test_admin_settle_needs_amount(self):
        claim = self.filed_claim()
        admin = client_for(self.admin)
        admin.post(f"{CLAIMS}{claim.pk}/request-review/", {}, format="json")
        res = admin.post(f"{CLAIMS}{claim.pk}/settle/", {}, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        res = admin.post(f"{CLAIMS}{claim.pk}/settle/", {"settlement_amount": "42000.00"},
                         format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(float(res.data["settlement_amount"]), 42000.0)

    def test_admin_decline_needs_reason(self):
        claim = self.filed_claim()
        admin = client_for(self.admin)
        admin.post(f"{CLAIMS}{claim.pk}/request-review/", {}, format="json")
        self.assertEqual(admin.post(f"{CLAIMS}{claim.pk}/decline/", {}, format="json").status_code,
                         400)
        res = admin.post(f"{CLAIMS}{claim.pk}/decline/", {"note": "Not an insured peril"},
                         format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], InsuranceClaim.Status.DECLINED)

    def test_illegal_transition_via_api_is_400(self):
        claim = self.filed_claim()
        admin = client_for(self.admin)
        # settle straight from submitted (skipping review) is illegal even for the admin.
        res = admin.post(f"{CLAIMS}{claim.pk}/settle/", {"settlement_amount": "10.00"},
                         format="json")
        self.assertEqual(res.status_code, 400, res.data)

    def test_cross_tenant_claim_read_and_action_is_404(self):
        foreign = open_claim(self.other, make_policy(self.other, policy_number="OTHER-1"))
        # Reading a foreign claim, its timeline, and its evidence are all 404, never 403,
        # so the existence of another farmer's row is not confirmed.
        self.assertEqual(self.client.get(f"{CLAIMS}{foreign.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"{CLAIMS}{foreign.pk}/timeline/").status_code, 404)
        self.assertEqual(self.client.get(f"{CLAIMS}{foreign.pk}/documents/").status_code, 404)
        self.assertEqual(self.client.post(f"{CLAIMS}{foreign.pk}/submit/", {},
                                          format="json").status_code, 404)

    def test_only_a_draft_may_be_patched(self):
        draft = open_claim(self.farmer, self.policy)
        res = self.client.patch(f"{CLAIMS}{draft.pk}/", {"description": "Reworded."},
                                format="json")
        self.assertEqual(res.status_code, 200, res.data)
        filed = self.filed_claim()
        res = self.client.patch(f"{CLAIMS}{filed.pk}/", {"description": "Nope."}, format="json")
        self.assertEqual(res.status_code, 400, res.data)

    def test_status_cannot_be_written_from_a_patch_body(self):
        draft = open_claim(self.farmer, self.policy)
        res = self.client.patch(f"{CLAIMS}{draft.pk}/",
                                {"status": InsuranceClaim.Status.SETTLED}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        draft.refresh_from_db()
        self.assertEqual(draft.status, InsuranceClaim.Status.DRAFT)  # read-only, ignored

    def test_only_a_draft_may_be_deleted(self):
        filed = self.filed_claim()
        res = self.client.delete(f"{CLAIMS}{filed.pk}/")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertTrue(InsuranceClaim.objects.filter(pk=filed.pk).exists())
        draft = open_claim(self.farmer, self.policy)
        self.assertEqual(self.client.delete(f"{CLAIMS}{draft.pk}/").status_code, 204)

    def test_claim_list_is_scoped_and_filterable(self):
        open_claim(self.farmer, self.policy)
        open_claim(self.other, make_policy(self.other, policy_number="SC-1"))
        res = self.client.get(CLAIMS)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["farmer"], self.farmer.pk)
        filed = self.filed_claim()
        self.assertEqual(self.client.get(CLAIMS, {"open": "true"}).data["count"], 1)
        self.assertEqual(self.client.get(CLAIMS, {"status": "draft"}).data["count"], 1)

    def test_admin_sees_all_claims(self):
        open_claim(self.farmer, self.policy)
        open_claim(self.other, make_policy(self.other, policy_number="AD-1"))
        res = client_for(self.admin).get(CLAIMS)
        self.assertEqual(res.data["count"], 2)

    def test_timeline_is_ordered_oldest_first(self):
        claim = self.filed_claim()
        services.request_review(claim.pk, self.admin)
        res = self.client.get(f"{CLAIMS}{claim.pk}/timeline/")
        self.assertEqual(res.status_code, 200, res.data)
        rows = res.data
        self.assertEqual([r["to_status"] for r in rows],
                         [InsuranceClaim.Status.DRAFT, InsuranceClaim.Status.SUBMITTED,
                          InsuranceClaim.Status.UNDER_REVIEW])
        self.assertEqual(rows[0]["from_status_display"], "New")


# --------------------------------------------------------------------- documents


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix="agrisathi-insurance-media-"))
class ClaimDocumentTests(TestCase):
    def setUp(self):
        self.farmer = make_farmer("doc_farmer")
        self.other = make_farmer("doc_other")
        self.admin = make_admin()
        self.client = client_for(self.farmer)
        self.policy = make_policy(self.farmer)
        self.claim = open_claim(self.farmer, self.policy)

    def upload(self, client, claim, **kw):
        return client.post(f"{CLAIMS}{claim.pk}/documents/", doc(**kw), format="multipart")

    def test_upload_evidence_to_a_draft(self):
        res = self.upload(self.client, self.claim)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["uploaded_by_name"], "doc_farmer")
        self.assertEqual(ClaimDocument.objects.filter(claim=self.claim).count(), 1)
        self.assertIn("insurance/claims/", ClaimDocument.objects.get().file.name)

    def test_list_documents_is_scoped(self):
        self.upload(self.client, self.claim)
        res = self.client.get(f"{CLAIMS}{self.claim.pk}/documents/")
        self.assertEqual(res.data["count"], 1)
        foreign = open_claim(self.other, make_policy(self.other, policy_number="DOC-OTHER"))
        self.assertEqual(self.client.get(f"{CLAIMS}{foreign.pk}/documents/").status_code, 404)

    def test_oversize_upload_is_refused(self):
        big = SimpleUploadedFile("big.jpg", b"\x00" * (services.MAX_UPLOAD_BYTES + 1024),
                                 content_type="image/jpeg")
        res = self.client.post(f"{CLAIMS}{self.claim.pk}/documents/",
                               {"file": big, "label": "huge"}, format="multipart")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertEqual(ClaimDocument.objects.count(), 0)

    def test_missing_file_is_refused(self):
        res = self.client.post(f"{CLAIMS}{self.claim.pk}/documents/", {"label": "none"},
                               format="multipart")
        self.assertEqual(res.status_code, 400, res.data)

    def test_cannot_add_evidence_to_a_withdrawn_claim(self):
        services.withdraw_claim(self.claim.pk, self.farmer)
        res = self.upload(self.client, self.claim)
        self.assertEqual(res.status_code, 400, res.data)

    def test_uploader_can_delete_their_document(self):
        res = self.upload(self.client, self.claim)
        doc_id = res.data["id"]
        self.assertTrue(res.data["can_delete"])
        del_res = self.client.delete(f"{DOCUMENTS}{doc_id}/")
        self.assertEqual(del_res.status_code, 204)
        self.assertEqual(ClaimDocument.objects.count(), 0)

    def test_another_farmer_cannot_read_or_delete_the_document(self):
        res = self.upload(self.client, self.claim)
        doc_id = res.data["id"]
        other_client = client_for(self.other)
        self.assertEqual(other_client.get(f"{DOCUMENTS}{doc_id}/").status_code, 404)
        self.assertEqual(other_client.delete(f"{DOCUMENTS}{doc_id}/").status_code, 404)

    def test_deleting_document_logs_an_event(self):
        res = self.upload(self.client, self.claim, label="Pre-harvest photo")
        doc_id = res.data["id"]
        self.client.delete(f"{DOCUMENTS}{doc_id}/")
        notes = [e.note for e in self.claim.events.all()]
        self.assertTrue(any("Evidence removed" in n for n in notes))

    def test_admin_can_upload_and_delete_on_any_claim(self):
        res = self.upload(client_for(self.admin), self.claim)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data["can_delete"])


# --------------------------------------------------------------------- summary


class SummaryTests(TestCase):
    def setUp(self):
        self.farmer = make_farmer("sum_farmer")
        self.other = make_farmer("sum_other")
        self.admin = make_admin()
        self.buyer = make_buyer("sum_buyer")

    def test_unauthenticated_is_401(self):
        self.assertEqual(APIClient().get(SUMMARY).status_code, 401)

    def test_buyer_workspace_gate(self):
        res = client_for(self.buyer).get(SUMMARY)
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.data["error"]["code"], "workspace_not_granted")

    def test_fresh_farmer_sees_honest_zeros_and_nulls(self):
        res = client_for(self.farmer).get(SUMMARY)
        self.assertEqual(res.status_code, 200, res.data)
        body = res.data
        self.assertTrue(body["success"])
        self.assertEqual(body["scope"], "your records")
        self.assertEqual(body["policies_on_file"], 0)
        self.assertEqual(body["open_claims"], 0)
        self.assertEqual(body["settled_value"], None)
        self.assertIsNotNone(body["settled_value_reason"])
        self.assertEqual(body["avg_days_to_decision"], None)
        self.assertIsNotNone(body["avg_days_to_decision_reason"])

    def test_settled_value_and_average_come_from_real_rows(self):
        policy = make_policy(self.farmer)
        to_draft_through_settled(self.farmer, self.admin, policy)
        body = client_for(self.farmer).get(SUMMARY).data
        self.assertEqual(body["policies_on_file"], 1)
        self.assertEqual(body["settled_claims"], 1)
        self.assertEqual(body["settled_value"], 40000.0)
        self.assertIsNone(body["settled_value_reason"])
        self.assertEqual(body["avg_days_to_decision"], 0.0)
        self.assertIsNone(body["avg_days_to_decision_reason"])

    def test_summary_only_covers_the_callers_own_rows(self):
        make_policy(self.other)
        open_claim(self.other, make_policy(self.other, policy_number="S-OTHER"))
        body = client_for(self.farmer).get(SUMMARY).data
        self.assertEqual(body["policies_on_file"], 0)
        self.assertEqual(body["draft_claims"], 0)

    def test_admin_scope_is_all_records(self):
        policy = make_policy(self.farmer)
        make_policy(self.other)
        to_draft_through_settled(self.farmer, self.admin, policy)
        body = client_for(self.admin).get(SUMMARY).data
        self.assertEqual(body["scope"], "all records")
        self.assertEqual(body["policies_on_file"], 2)
        self.assertEqual(body["settled_claims"], 1)

    def test_open_and_renewal_counts_are_real(self):
        policy = make_policy(self.farmer, end_date=TODAY + timedelta(days=10))
        claim = open_claim(self.farmer, policy)
        services.submit_claim(claim.pk, self.farmer)
        body = client_for(self.farmer).get(SUMMARY).data
        self.assertEqual(body["policies_renewal_due"], 1)
        self.assertEqual(body["open_claims"], 1)


# --------------------------------------------------------------- transition table


class TransitionGraphIntegrityTests(TestCase):
    def test_graph_matches_the_declared_machine(self):
        self.assertEqual(
            services.CLAIM_TRANSITIONS[InsuranceClaim.Status.DRAFT],
            {InsuranceClaim.Status.SUBMITTED, InsuranceClaim.Status.WITHDRAWN})
        self.assertEqual(services.CLAIM_TRANSITIONS[InsuranceClaim.Status.WITHDRAWN], set())
        self.assertEqual(services.CLAIM_TRANSITIONS[InsuranceClaim.Status.CLOSED], set())
        self.assertEqual(services.CLAIM_TRANSITIONS[InsuranceClaim.Status.SETTLED],
                         {InsuranceClaim.Status.CLOSED})

    def test_every_status_is_a_key(self):
        for status in InsuranceClaim.Status.values:
            self.assertIn(status, services.CLAIM_TRANSITIONS)

    def test_can_move_agrees_with_the_graph_for_a_farmer(self):
        farmer = make_farmer("canmove")
        admin = make_admin()
        policy = make_policy(farmer)
        draft = open_claim(farmer, policy)
        self.assertTrue(services.can_move(draft, farmer, InsuranceClaim.Status.SUBMITTED))
        self.assertFalse(services.can_move(draft, farmer, InsuranceClaim.Status.SETTLED))
        self.assertFalse(services.can_move(draft, admin, InsuranceClaim.Status.SETTLED))

    def test_can_predicates_track_owner_and_status(self):
        farmer = make_farmer("canpred")
        stranger = make_farmer("canpred2")
        admin = make_admin()
        policy = make_policy(farmer)
        draft = open_claim(farmer, policy)
        self.assertTrue(services.can_edit_claim(draft, farmer))
        self.assertTrue(services.can_edit_claim(draft, admin))
        self.assertFalse(services.can_edit_claim(draft, stranger))
        self.assertTrue(services.can_add_document(draft, farmer))
        services.withdraw_claim(draft.pk, farmer)
        draft.refresh_from_db()
        self.assertFalse(services.can_add_document(draft, farmer))
        self.assertFalse(services.can_move(draft, farmer, InsuranceClaim.Status.SUBMITTED))

    def test_can_manage_policy_predicate(self):
        farmer = make_farmer("canpol")
        other = make_farmer("canpol2")
        admin = make_admin()
        policy = make_policy(farmer)
        self.assertTrue(services.can_manage_policy(policy, farmer))
        self.assertTrue(services.can_manage_policy(policy, admin))
        self.assertFalse(services.can_manage_policy(policy, other))
