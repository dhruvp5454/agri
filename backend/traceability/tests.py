"""Crop traceability tests.

What these are really about:

* **the public payload is the product** - `/public/{code}/` answers with no credentials, 404s a
  draft and a withdrawn lot exactly like a code that never existed, and the body must not carry
  a phone, an email, an exact address, a coordinate, a money figure, an internal id or another
  farmer's row. Those are asserted on the JSON, key by key and literal by literal;
* **Django decides** - a buyer token with no farmer grant is refused with `workspace_not_granted`
  on every write, another farmer's lot is a 404 rather than a 403, and the publish machine only
  moves along `services.TRANSITIONS`, whichever endpoint or service entry point asked;
* **nothing is invented** - the code is random, `published_at` is a clock stamp, a scan is a
  count with no identity attached, and every summary figure is an aggregate over the caller's
  own rows, with `None` plus a `reason` where a denominator is empty;
* **the passport is honest about its own limits** - a journey stage carries the source of its
  words, "checked" exists only as a stamp an administrator actually recorded, and the public
  page shows the fact of a check without the checker's name or note.
"""
import io
from datetime import timedelta
from decimal import Decimal
from urllib.parse import quote

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.test import APIClient

from accounts.models import Role
from accounts.services import grant_role, revoke_role
from core.factories import auth_client, make_user
from core.permissions import IsOwner
from farms.models import Farm
from marketplace.models import ProduceListing
from traceability import services
from traceability.models import (CODE_ALPHABET, CODE_LENGTH, CODE_PREFIX, BatchEvent,
                                 BatchScan, ProduceBatch)
from traceability.serializers import PublicBatchSerializer

BATCHES = "/api/v1/traceability/batches/"
LOOKUP = "/api/v1/traceability/lookup/"
SUMMARY = "/api/v1/traceability/summary/"

YESTERDAY = timezone.localdate() - timedelta(days=1)
TODAY = timezone.localdate()

#: The farmer's own view of a lot - the exact field list the pages and the dashboard strip read.
PRIVATE_KEYS = [
    "id", "public_code", "qr_target", "status", "status_display", "is_published", "farmer",
    "farmer_name", "farm", "farm_name", "crop_name", "variety", "quantity_quintal",
    "quantity_band", "harvest_date", "grade", "grade_display", "moisture_percent",
    "packaging", "notes", "listing", "listing_label", "share_location", "share_contact",
    "published_at", "event_count", "scan_count", "events", "verified_stages",
    "verification_meaning", "created_at", "updated_at",
    "can_manage", "can_publish", "can_withdraw",
]

#: What a stranger with a QR code gets. `success` is the envelope every AgriSathi client knows.
PUBLIC_KEYS = {
    "success", "public_code", "crop_name", "variety", "harvest_date", "grade",
    "grade_display", "quantity_band", "farmer_name", "published_at", "share_location",
    "location_label", "share_contact", "contact_label", "events", "field_provenance",
    "checked_stages", "verification_meaning",
}

#: The passport on a stranger's screen: who typed each stage, and whether a check was recorded.
#: Never a username, and never the checker's note.
EVENT_KEYS = {"stage", "stage_display", "occurred_on", "label", "note", "provenance",
              "provenance_label", "checked", "checked_on"}

PRIVATE_EVENT_KEYS = {"id", "batch", "stage", "stage_display", "occurred_on", "label", "note",
                      "recorded_by", "recorded_by_name", "provenance", "provenance_label",
                      "checked", "checked_on", "verified_by_name",
                      "verification_note", "can_verify", "created_at"}


def make_farm(owner, **overrides):
    defaults = dict(owner=owner, name="Plot 14", location="House no 7, MG Road, Nashik",
                    village="Kadane", district="Nashik", state="Maharashtra",
                    area=Decimal("2.500"), latitude=Decimal("20.123456"),
                    longitude=Decimal("73.765432"))
    defaults.update(overrides)
    return Farm.objects.create(**defaults)


def make_listing(seller, **overrides):
    defaults = dict(seller=seller, crop_name="Onion", quantity=Decimal("40.00"),
                    unit=ProduceListing.Unit.QUINTAL, price_per_unit=Decimal("1500.00"),
                    location="Nashik", state="Maharashtra")
    defaults.update(overrides)
    return ProduceListing.objects.create(**defaults)


def make_batch(farmer, **overrides):
    """A stored lot, created directly so the tests do not depend on the API layer."""
    defaults = dict(farmer=farmer, crop_name="Onion", variety="Nashik Red",
                    quantity_quintal=Decimal("18.500"), harvest_date=YESTERDAY,
                    grade=ProduceBatch.Grade.A, packaging="Jute sack, 50 kg")
    defaults.update(overrides)
    return ProduceBatch.objects.create(**defaults)


def live_batch(farmer, **overrides):
    batch = make_batch(farmer, **overrides)
    return services.publish_batch(batch_id=batch.pk, actor=farmer)


def make_event(batch, actor, **overrides):
    defaults = dict(batch=batch, stage=BatchEvent.Stage.HARVESTED, occurred_on=YESTERDAY,
                    label="Cut and cured in the shade", recorded_by=actor)
    defaults.update(overrides)
    return BatchEvent.objects.create(**defaults)


def client_for(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


def post(client, url, payload=None):
    return client.post(url, payload if payload is not None else {}, format="json")


def buyer_only(username):
    """An account with the buyer workspace and no farmer grant (every user starts as a farmer)."""
    user = make_user(username)
    revoke_role(user, Role.FARMER)
    grant_role(user, Role.BUYER)
    return user


def body_of(response):
    """The raw body as text. `errors="replace"` because the QR endpoint answers in PNG bytes."""
    return response.content.decode("utf-8", errors="replace")


class CodeGenerationTests(TestCase):
    def test_code_shape_is_prefix_plus_random_uppercase_characters(self):
        batch = make_batch(make_user("gen_farmer"))
        self.assertTrue(batch.public_code.startswith(CODE_PREFIX))
        tail = batch.public_code[len(CODE_PREFIX):]
        self.assertEqual(len(tail), CODE_LENGTH)
        self.assertTrue(set(tail) <= set(CODE_ALPHABET), tail)
        self.assertEqual(len(batch.public_code), 14)

    def test_codes_are_never_sequential_and_never_repeat(self):
        farmer = make_user("gen_farmer2")
        codes = [make_batch(farmer).public_code for _ in range(30)]
        self.assertEqual(len(set(codes)), 30)
        # A sequential generator would leave the numeric part sorted the same way twice.
        tails = [code[4:] for code in codes]
        self.assertNotEqual(tails, sorted(tails))
        self.assertNotEqual(tails, sorted(tails, reverse=True))

    def test_the_alphabet_drops_the_symbols_people_misread(self):
        self.assertEqual(len(CODE_ALPHABET), 32)
        for ambiguous in ("I", "O", "0", "1"):
            self.assertNotIn(ambiguous, CODE_ALPHABET)

    def test_public_code_is_unique_at_the_database_level(self):
        farmer = make_user("gen_farmer3")
        batch = make_batch(farmer)
        other = make_batch(farmer)
        other.public_code = batch.public_code
        with self.assertRaises(Exception):
            other.save(force_insert=True)

    def test_a_body_can_never_choose_the_code(self):
        client = client_for(make_user("gen_farmer4"))
        response = post(client, BATCHES, {
            "crop_name": "Wheat", "quantity_quintal": "12", "harvest_date": YESTERDAY.isoformat(),
            "public_code": "AGT-HACKED00", "status": "published",
            "published_at": "2020-01-01T00:00:00Z",
        })
        self.assertEqual(response.status_code, 201, response.data)
        batch = ProduceBatch.objects.get(pk=response.data["id"])
        self.assertNotEqual(batch.public_code, "AGT-HACKED00")
        self.assertEqual(batch.status, ProduceBatch.Status.DRAFT)
        self.assertIsNone(batch.published_at)
        self.assertEqual(response.data["status_display"], "Draft")


class NormalizeCodeTests(TestCase):
    def test_case_spaces_and_a_whole_scanned_url_all_reduce_to_the_code(self):
        self.assertEqual(services.normalize_code("agt-abc"), "AGT-ABC")
        self.assertEqual(services.normalize_code("  AGT-abc \n"), "AGT-ABC")
        self.assertEqual(services.normalize_code("http://localhost:5173/verify/agt-abc"),
                         "AGT-ABC")
        self.assertEqual(services.normalize_code("/verify/AGT-ABC/"), "AGT-ABC")
        self.assertEqual(services.normalize_code("https://x/verify/AGT-ABC?src=label"),
                         "AGT-ABC")
        self.assertEqual(services.normalize_code(None), "")
        self.assertEqual(services.normalize_code("   "), "")
        self.assertEqual(services.normalize_code("AGT-AB#C"), "AGT-AB")

    def test_an_absurd_input_is_refused_without_touching_the_database(self):
        self.assertIsNone(services.find_published("x" * (services.MAX_CODE_LENGTH + 1)))
        self.assertIsNone(services.find_published(""))
        self.assertIsNone(services.find_published("not a code at all"))


class QuantityBandTests(TestCase):
    def setUp(self):
        self.farmer = make_user("band_farmer")

    def band(self, quantity):
        return make_batch(self.farmer, quantity_quintal=Decimal(quantity))

    def test_bands_are_left_open_and_cover_every_positive_quantity(self):
        cases = [("0.5", "Under 1 quintal"), ("0.999", "Under 1 quintal"),
                 ("1", "1 to 10 quintals"), ("9.999", "1 to 10 quintals"),
                 ("10", "10 to 50 quintals"), ("49.9", "10 to 50 quintals"),
                 ("50", "50 to 100 quintals"), ("99.5", "50 to 100 quintals"),
                 ("100", "Over 100 quintals"), ("1200.000", "Over 100 quintals")]
        for quantity, label in cases:
            self.assertEqual(self.band(quantity).quantity_band, label, quantity)

    def test_the_band_comes_from_the_stored_figure_not_from_a_second_number(self):
        batch = self.band("18.500")
        self.assertEqual(batch.quantity_quintal, Decimal("18.500"))
        self.assertEqual(batch.quantity_band, "10 to 50 quintals")


class LocationGatingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("loc_farmer")

    def test_coarse_location_reads_village_district_state_and_never_the_address(self):
        farm = make_farm(self.farmer)
        batch = make_batch(self.farmer, farm=farm)
        self.assertEqual(batch.coarse_location, "Kadane, Nashik, Maharashtra")
        self.assertNotIn("House no 7", batch.coarse_location)
        self.assertNotIn("20.123456", str(batch.coarse_location))

    def test_no_farm_or_no_coarse_columns_is_no_label(self):
        self.assertIsNone(make_batch(self.farmer).coarse_location)
        bare = make_farm(self.farmer, village="", district="", state="",
                         location="Somewhere exact")
        self.assertIsNone(make_batch(self.farmer, farm=bare).coarse_location)

    def test_farmer_display_name_prefers_the_name_the_account_carries(self):
        named = make_user("loc_named", first_name="Asha", last_name="Pawar")
        self.assertEqual(services.farmer_display_name(named), "Asha Pawar")
        self.assertEqual(services.farmer_display_name(self.farmer), "loc_farmer")
        # Email is never a display name, whatever the account holds.
        named.email = "asha@example.com"
        self.assertEqual(services.farmer_display_name(named), "Asha Pawar")


class BatchCreateApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("create_farmer")
        self.client_api = client_for(self.farmer)
        self.payload = {"crop_name": "Tomato", "variety": "Pusa Ruby",
                        "quantity_quintal": "24.000",
                        "harvest_date": YESTERDAY.isoformat(), "grade": "b",
                        "moisture_percent": "12.50", "packaging": "Crates",
                        "notes": "Cooled within two hours of cutting."}

    def create(self, **overrides):
        body = dict(self.payload)
        body.update(overrides)
        return post(self.client_api, BATCHES, body)

    def test_a_farmer_stores_a_draft_lot_with_a_minted_code(self):
        response = self.create()
        self.assertEqual(response.status_code, 201, response.data)
        batch = ProduceBatch.objects.get(pk=response.data["id"])
        self.assertEqual(batch.farmer, self.farmer)
        self.assertEqual(batch.status, ProduceBatch.Status.DRAFT)
        self.assertIsNone(batch.published_at)
        self.assertEqual(batch.crop_name, "Tomato")
        self.assertEqual(batch.grade, "b")
        self.assertEqual(batch.moisture_percent, Decimal("12.50"))
        self.assertFalse(batch.share_location)
        self.assertFalse(batch.share_contact)
        self.assertEqual(response.data["event_count"], 0)
        self.assertEqual(response.data["scan_count"], 0)
        self.assertEqual(response.data["events"], [])
        self.assertEqual(response.data["quantity_band"], "10 to 50 quintals")
        self.assertEqual(response.data["farmer_name"], "create_farmer")
        self.assertTrue(response.data["can_manage"])
        self.assertTrue(response.data["can_publish"])
        self.assertFalse(response.data["can_withdraw"])
        self.assertFalse(response.data["is_published"])

    def test_private_field_list_is_exactly_the_contract(self):
        response = self.create()
        self.assertEqual(sorted(response.data), sorted(PRIVATE_KEYS))
        self.assertEqual(response.data["events"], [])

    def test_qr_target_is_the_public_page_for_this_code(self):
        response = self.create()
        base = settings.TRACE_PUBLIC_BASE_URL.rstrip("/")
        self.assertEqual(
            response.data["qr_target"], f"{base}/verify/{response.data['public_code']}")

    def test_anonymous_may_not_record_a_lot(self):
        response = APIClient().post(BATCHES, self.payload, format="json")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(ProduceBatch.objects.count(), 0)

    def test_a_non_farmer_workspace_is_refused_with_the_house_error_code(self):
        buyer = buyer_only("create_buyer")
        response = client_for(buyer).post(BATCHES, self.payload, format="json")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(response.data["error"]["code"], "workspace_not_granted")
        self.assertIn("Farmer workspace", response.data["error"]["message"])
        self.assertEqual(ProduceBatch.objects.count(), 0)

    def test_an_unapproved_farmer_grant_is_not_a_workspace(self):
        pending = make_user("create_pending")
        revoke_role(pending, Role.FARMER)
        grant_role(pending, Role.FARMER, is_approved=False)
        response = client_for(pending).post(BATCHES, self.payload, format="json")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(response.data["error"]["code"], "workspace_not_granted")

    def test_an_administrator_may_record_a_lot_for_oversight(self):
        admin = make_user("create_admin", is_staff=True)
        response = client_for(admin).post(BATCHES, self.payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(ProduceBatch.objects.filter(farmer=admin).count(), 1)

    def test_required_fields_and_choices_are_checked_by_the_server(self):
        for bad in ({"crop_name": "   "}, {"crop_name": ""},
                    {"quantity_quintal": "0"}, {"quantity_quintal": "-5"},
                    {"harvest_date": (TODAY + timedelta(days=3)).isoformat()},
                    {"grade": "premium"}, {"moisture_percent": "140"},
                    {"moisture_percent": "-1"}, {"quantity_quintal": "abc"}):
            response = self.create(**bad)
            self.assertEqual(response.status_code, 400, f"{bad}: {response.data}")
            field = next(iter(bad))
            self.assertIn(field, response.data["error"]["errors"], field)
        self.assertEqual(ProduceBatch.objects.count(), 0)

    def test_missing_required_fields_are_named(self):
        for field in ("crop_name", "quantity_quintal", "harvest_date"):
            body = dict(self.payload)
            del body[field]
            response = post(self.client_api, BATCHES, body)
            self.assertEqual(response.status_code, 400, f"{field}: {response.data}")
            self.assertIn(field, response.data["error"]["errors"])

    def test_only_the_caller_s_own_farm_and_listing_may_be_linked(self):
        stranger = make_user("create_stranger")
        their_farm = make_farm(stranger)
        their_listing = make_listing(stranger)
        response = self.create(farm=their_farm.id)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("your own farms", str(response.data["error"]["errors"]["farm"]))
        response = self.create(listing=their_listing.id)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("listing", response.data["error"]["errors"])

        mine_farm = make_farm(self.farmer, name="River plot")
        mine_listing = make_listing(self.farmer, crop_name="Tomato")
        response = self.create(farm=mine_farm.id, listing=mine_listing.id)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["farm_name"], "River plot")
        self.assertEqual(response.data["listing_label"], "Tomato (40.00 Quintal)")

    def test_the_service_refuses_the_same_things_the_endpoint_does(self):
        stranger = make_user("create_stranger2")
        with self.assertRaises(ValidationError):
            services.create_batch(actor=self.farmer, crop_name="Okra", harvest_date=YESTERDAY,
                                  quantity_quintal=Decimal("3"), moisture_percent=Decimal("140"))
        with self.assertRaises(ValidationError):
            services.create_batch(actor=self.farmer, crop_name="  ", harvest_date=YESTERDAY,
                                  quantity_quintal=Decimal("3"))
        with self.assertRaises(ValidationError):
            services.create_batch(actor=self.farmer, crop_name="Okra",
                                  harvest_date=TODAY + timedelta(days=1),
                                  quantity_quintal=Decimal("3"))
        with self.assertRaises(ValidationError):
            services.create_batch(actor=self.farmer, crop_name="Okra", harvest_date=YESTERDAY,
                                  quantity_quintal=Decimal("0"))
        with self.assertRaises(ValidationError):
            services.create_batch(actor=self.farmer, crop_name="Okra", harvest_date=YESTERDAY,
                                  quantity_quintal=Decimal("3"), farm=make_farm(stranger))
        with self.assertRaises(ValidationError):
            services.create_batch(actor=self.farmer, crop_name="Okra", harvest_date=YESTERDAY,
                                  quantity_quintal=Decimal("3"),
                                  listing=make_listing(stranger))
        with self.assertRaises(PermissionDenied):
            services.create_batch(actor=buyer_only("create_buyer2"), crop_name="Okra",
                                  harvest_date=YESTERDAY, quantity_quintal=Decimal("3"))
        self.assertEqual(ProduceBatch.objects.count(), 0)

    def test_an_admin_may_filing_for_a_farmer_reference_their_farm(self):
        admin = make_user("create_admin2", is_staff=True)
        farmer = make_user("create_farmer9")
        farm = make_farm(farmer)
        batch = services.create_batch(actor=admin, farmer=farmer, crop_name="Okra",
                                      harvest_date=YESTERDAY, quantity_quintal=Decimal("3"),
                                      farm=farm)
        self.assertEqual(batch.farmer, farmer)
        self.assertEqual(batch.farm, farm)


class BatchVisibilityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer_a = make_user("vis_farmer_a")
        self.farmer_b = make_user("vis_farmer_b")
        self.admin = make_user("vis_admin", is_staff=True)
        self.a_client = client_for(self.farmer_a)
        self.b_client = client_for(self.farmer_b)
        self.admin_client = client_for(self.admin)
        self.mine = make_batch(self.farmer_a)
        self.theirs = make_batch(self.farmer_b)

    def results(self, client, **params):
        return client.get(BATCHES, params).data

    def test_each_farmer_lists_only_their_own_lots(self):
        rows = self.results(self.a_client)
        self.assertEqual(rows["count"], 1)
        self.assertEqual([row["public_code"] for row in rows["results"]], [self.mine.public_code])
        rows = self.results(self.b_client)
        self.assertEqual(rows["count"], 1)
        self.assertEqual([row["id"] for row in rows["results"]], [self.theirs.id])

    def test_a_stranger_s_lot_is_a_404_on_every_surface(self):
        read_urls = [f"{BATCHES}{self.theirs.id}/", f"{BATCHES}{self.theirs.id}/events/",
                     f"{BATCHES}{self.theirs.id}/qr/"]
        for url in read_urls:
            response = self.a_client.get(url)
            self.assertEqual(response.status_code, 404, f"{url}: {response.data}")
        for name in ("publish", "withdraw"):
            response = post(self.a_client, f"{BATCHES}{self.theirs.id}/{name}/")
            self.assertEqual(response.status_code, 404, f"{name}: {response.data}")
        self.assertEqual(self.a_client.patch(f"{BATCHES}{self.theirs.id}/",
                                             {"crop_name": "Hijacked"}, format="json")
                         .status_code, 404)
        self.assertEqual(self.a_client.delete(f"{BATCHES}{self.theirs.id}/").status_code, 404)
        self.assertEqual(post(self.a_client, f"{BATCHES}{self.theirs.id}/events/",
                              {"stage": "sold", "occurred_on": YESTERDAY.isoformat()}).status_code,
                         404)
        self.assertEqual(ProduceBatch.objects.get(pk=self.theirs.pk).crop_name, "Onion")
        self.assertEqual(self.theirs.events.count(), 0)

    def test_an_administrator_sees_every_lot_for_oversight(self):
        rows = self.results(self.admin_client)
        self.assertEqual(rows["count"], 2)
        self.assertEqual(self.admin_client.get(f"{BATCHES}{self.theirs.id}/").status_code, 200)

    def test_anonymous_sees_no_private_rows_at_all(self):
        self.assertEqual(APIClient().get(BATCHES).status_code, 401)
        self.assertEqual(APIClient().get(f"{BATCHES}{self.mine.id}/").status_code, 401)
        self.assertEqual(APIClient().get(SUMMARY).status_code, 401)

    def test_filters_on_status_farm_crop_code_and_search(self):
        second = make_batch(self.farmer_a, crop_name="Okra",
                            farm=make_farm(self.farmer_a, name="Hill plot"))
        services.publish_batch(batch_id=second.pk, actor=self.farmer_a)
        self.assertEqual(self.results(self.a_client, status="draft")["count"], 1)
        self.assertEqual(self.results(self.a_client, status="published,draft")["count"], 2)
        self.assertEqual(self.results(self.a_client, status="nonsense")["count"], 0)
        self.assertEqual(self.results(self.a_client, crop="okra")["count"], 1)
        self.assertEqual(self.results(self.a_client, code=second.public_code.lower())["count"], 1)
        # Both lots carry this variety, so a search finds both; the crop narrows it to one.
        self.assertEqual(self.results(self.a_client, search="Nashik Red")["count"], 2)
        self.assertEqual(self.results(self.a_client, search="Okra")["count"], 1)
        self.assertEqual(self.results(self.a_client, search=second.public_code)["count"], 1)
        self.assertEqual(self.results(self.a_client, farm=second.farm_id)["count"], 1)
        self.assertEqual(self.results(self.a_client, farm="not-a-number")["count"], 2)

    def test_ordering_is_an_allowlist_and_paging_is_the_project_envelope(self):
        for offset in range(3):
            make_batch(self.farmer_a, crop_name=f"Old {offset}")
        rows = self.results(self.a_client, page_size=2)
        self.assertEqual(set(rows), {"count", "next", "previous", "results"})
        self.assertEqual(rows["count"], 4)
        ordered = self.results(self.a_client, ordering="harvest_date")
        dates = [row["harvest_date"] for row in ordered["results"]]
        self.assertEqual(dates, sorted(dates))
        # A token outside the allowlist changes nothing rather than throwing.
        self.assertEqual(self.results(self.a_client, ordering="password")["count"], 4)

    def test_counts_and_flags_are_this_lot_and_this_caller(self):
        make_event(self.mine, self.farmer_a)
        make_event(self.mine, self.farmer_a, stage=BatchEvent.Stage.GRADED,
                   occurred_on=TODAY, label="Sorted by hand")
        services.record_scan(batch=self.mine)
        payload = self.a_client.get(f"{BATCHES}{self.mine.id}/").data
        self.assertEqual(payload["event_count"], 2)
        self.assertEqual(payload["scan_count"], 1)
        self.assertEqual([event["stage"] for event in payload["events"]],
                         ["harvested", "graded"])
        self.assertEqual(set(payload["events"][0]), PRIVATE_EVENT_KEYS)
        self.assertEqual(payload["events"][0]["recorded_by_name"], "vis_farmer_a")
        # Admins read the same row with the same flags: they may manage it.
        self.assertTrue(self.admin_client.get(f"{BATCHES}{self.mine.id}/").data["can_manage"])


class BatchEditTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("edit_farmer")
        self.other = make_user("edit_other")
        self.client_api = client_for(self.farmer)
        self.batch = live_batch(self.farmer)
        self.url = f"{BATCHES}{self.batch.id}/"

    def test_a_partial_edit_keeps_the_code_and_the_publication(self):
        before = self.batch.public_code
        response = self.client_api.patch(self.url, {"variety": "Nashik Late"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.variety, "Nashik Late")
        self.assertEqual(self.batch.public_code, before)
        self.assertEqual(self.batch.status, ProduceBatch.Status.PUBLISHED)
        self.assertIsNotNone(self.batch.published_at)

    def test_a_full_put_writes_every_writable_field(self):
        farm = make_farm(self.farmer, name="Low plot")
        listing = make_listing(self.farmer, crop_name="Garlic")
        response = self.client_api.put(self.url, {
            "crop_name": "Garlic", "variety": "Gwalior", "quantity_quintal": "7.250",
            "harvest_date": YESTERDAY.isoformat(), "grade": "c", "moisture_percent": "8.00",
            "packaging": "Net sack", "notes": "Cured in the shade.", "farm": farm.id,
            "listing": listing.id, "share_location": True, "share_contact": False,
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.crop_name, "Garlic")
        self.assertEqual(self.batch.variety, "Gwalior")
        self.assertEqual(self.batch.quantity_quintal, Decimal("7.250"))
        self.assertEqual(self.batch.grade, "c")
        self.assertEqual(self.batch.moisture_percent, Decimal("8.00"))
        self.assertEqual(self.batch.packaging, "Net sack")
        self.assertEqual(self.batch.farm, farm)
        self.assertEqual(self.batch.listing, listing)
        self.assertTrue(self.batch.share_location)
        self.assertFalse(self.batch.share_contact)
        # An edit writes the fields it names and nothing else - a PUT that leaves `variety` out
        # must not quietly blank a value the farmer already published.
        self.client_api.put(self.url, {"crop_name": "Ginger", "quantity_quintal": "3.000",
                                       "harvest_date": YESTERDAY.isoformat()}, format="json")
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.crop_name, "Ginger")
        self.assertEqual(self.batch.variety, "Gwalior")
        self.assertEqual(self.batch.moisture_percent, Decimal("8.00"))
        self.assertEqual(self.batch.status, ProduceBatch.Status.PUBLISHED)

    def test_status_publication_and_code_cannot_be_written_through_an_edit(self):
        response = self.client_api.patch(self.url, {
            "crop_name": "Banana", "status": "draft", "published_at": None,
            "public_code": "AGT-ZZZZZZZZZZ", "farmer": self.other.id, "scan_count": 500,
            "event_count": 500, "quantity_band": "Over 100 quintals",
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.crop_name, "Banana")
        self.assertEqual(self.batch.status, ProduceBatch.Status.PUBLISHED)
        self.assertEqual(self.batch.farmer, self.farmer)
        self.assertNotEqual(self.batch.public_code, "AGT-ZZZZZZZZZZ")
        self.assertIsNotNone(self.batch.published_at)
        # A body of nothing but guarded keys changes nothing at all, and says so.
        refused = self.client_api.patch(self.url, {"status": "draft"}, format="json")
        self.assertEqual(refused.status_code, 400, refused.data)
        self.assertIn("fields", refused.data["error"]["errors"])
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.status, ProduceBatch.Status.PUBLISHED)

    def test_an_empty_edit_and_an_unknown_field_are_both_refused(self):
        response = self.client_api.patch(self.url, {}, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("fields", response.data["error"]["errors"])
        with self.assertRaises(ValidationError):
            services.update_batch(batch_id=self.batch.pk, actor=self.farmer,
                                  changes={"status": "draft"})
        with self.assertRaises(ValidationError):
            services.update_batch(batch_id=self.batch.pk, actor=self.farmer, changes={})
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.status, ProduceBatch.Status.PUBLISHED)

    def test_edit_validators_run_again(self):
        for bad in ({"crop_name": " "}, {"harvest_date": (TODAY + timedelta(days=2)).isoformat()},
                    {"quantity_quintal": "0"}, {"moisture_percent": "101"},
                    {"farm": make_farm(self.other).id}):
            response = self.client_api.patch(self.url, bad, format="json")
            self.assertEqual(response.status_code, 400, f"{bad}: {response.data}")
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.variety, "Nashik Red")

    def test_a_farmer_may_delete_their_own_lot_and_its_history_cascades(self):
        make_event(self.batch, self.farmer)
        services.record_scan(batch=self.batch)
        self.assertEqual(self.client_api.delete(self.url).status_code, 204)
        self.assertFalse(ProduceBatch.objects.filter(pk=self.batch.pk).exists())
        self.assertEqual(BatchEvent.objects.count(), 0)
        self.assertEqual(BatchScan.objects.count(), 0)

    def test_the_service_refuses_a_non_farmer_and_an_admin_may_delete(self):
        with self.assertRaises(PermissionDenied):
            services.delete_batch(batch_id=self.batch.pk, actor=buyer_only("edit_buyer"))
        admin = make_user("edit_admin", is_staff=True)
        self.assertEqual(client_for(admin).delete(self.url).status_code, 204)
        self.assertEqual(ProduceBatch.objects.count(), 0)

    def test_the_owner_alias_lets_core_is_guard_read_this_model(self):
        guard = IsOwner()
        request = type("R", (), {"user": self.farmer})()
        self.assertTrue(guard.has_object_permission(request, None, self.batch))
        foreign = type("R", (), {"user": self.other})()
        self.assertFalse(guard.has_object_permission(foreign, None, self.batch))


class PublishMachineTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("flow_farmer")
        self.client_api = client_for(self.farmer)
        self.batch = make_batch(self.farmer)
        self.url = f"{BATCHES}{self.batch.id}/"

    def act(self, name, payload=None):
        return post(self.client_api, f"{self.url}{name}/", payload)

    def refresh(self):
        self.batch.refresh_from_db()
        return self.batch

    def test_publish_makes_the_code_live_and_stamps_the_clock(self):
        started = timezone.now()
        response = self.act("publish")
        self.assertEqual(response.status_code, 200, response.data)
        batch = self.refresh()
        self.assertEqual(batch.status, ProduceBatch.Status.PUBLISHED)
        self.assertTrue(batch.is_published)
        self.assertGreaterEqual(batch.published_at, started)
        self.assertLessEqual(batch.published_at, timezone.now())
        self.assertTrue(response.data["is_published"])
        self.assertFalse(response.data["can_publish"])
        self.assertTrue(response.data["can_withdraw"])

    def test_withdraw_is_the_only_way_off_a_live_lot(self):
        self.act("publish")
        response = self.act("withdraw")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.refresh().status, ProduceBatch.Status.WITHDRAWN)
        self.assertFalse(response.data["can_withdraw"])
        self.assertTrue(response.data["can_publish"])

    def test_republishing_keeps_the_original_publication_stamp(self):
        self.act("publish")
        first = self.refresh().published_at
        self.act("withdraw")
        self.act("publish")
        self.assertEqual(self.refresh().published_at, first)
        self.assertEqual(self.refresh().status, ProduceBatch.Status.PUBLISHED)

    def test_illegal_moves_are_refused_and_change_nothing(self):
        response = self.act("withdraw")  # draft -> withdrawn is not in the graph
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("from 'draft' to 'withdrawn'", str(response.data["error"]["errors"]))
        self.assertEqual(self.refresh().status, ProduceBatch.Status.DRAFT)

        self.act("publish")
        response = self.act("publish")  # published -> published
        self.assertEqual(response.status_code, 400, response.data)
        response = self.act("withdraw")
        self.assertEqual(response.status_code, 200, response.data)
        response = self.act("withdraw")  # withdrawn -> withdrawn
        self.assertEqual(response.status_code, 400, response.data)

    def test_the_declared_graph_is_the_whole_machine(self):
        self.assertEqual(services.TRANSITIONS, {
            ProduceBatch.Status.DRAFT: {ProduceBatch.Status.PUBLISHED},
            ProduceBatch.Status.PUBLISHED: {ProduceBatch.Status.WITHDRAWN},
            ProduceBatch.Status.WITHDRAWN: {ProduceBatch.Status.PUBLISHED},
        })
        self.assertEqual(set(services.ACTION_TARGET), {"publish", "withdraw"})
        for status, targets in services.TRANSITIONS.items():
            self.assertEqual(services.ACTION_TARGET["publish"] in targets,
                             ProduceBatch.Status.DRAFT == status
                             or ProduceBatch.Status.WITHDRAWN == status)

    def test_the_service_refuses_the_same_moves_for_the_same_reasons(self):
        with self.assertRaises(ValidationError):
            services.withdraw_batch(batch_id=self.batch.pk, actor=self.farmer)
        services.publish_batch(batch_id=self.batch.pk, actor=self.farmer)
        with self.assertRaises(ValidationError):
            services.publish_batch(batch_id=self.batch.pk, actor=self.farmer)
        with self.assertRaises(ValidationError):
            services.publish_batch(batch_id=self.batch.pk + 4000, actor=self.farmer)

    def test_publish_needs_the_farmer_workspace_and_anonymity_is_refused(self):
        buyer = buyer_only("flow_buyer")
        response = client_for(buyer).post(f"{self.url}publish/", {}, format="json")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(response.data["error"]["code"], "workspace_not_granted")
        self.assertEqual(APIClient().post(f"{self.url}publish/", {}, format="json").status_code,
                         401)
        self.assertEqual(self.refresh().status, ProduceBatch.Status.DRAFT)

    def test_can_move_and_the_graph_never_disagree(self):
        admin = make_user("flow_admin", is_staff=True)
        outsider = buyer_only("flow_buyer2")
        for status, publishable, withdrawable in (
                (ProduceBatch.Status.DRAFT, True, False),
                (ProduceBatch.Status.PUBLISHED, False, True),
                (ProduceBatch.Status.WITHDRAWN, True, False)):
            self.batch.status = status
            self.batch.save(update_fields=["status"])
            self.assertEqual(
                services.can_move(self.batch, ProduceBatch.Status.PUBLISHED, self.farmer),
                publishable, status)
            self.assertEqual(
                services.can_move(self.batch, ProduceBatch.Status.WITHDRAWN, admin),
                withdrawable, status)
            # Nobody without the farmer workspace moves a lot, and the serializer's flags
            # (`can_publish` / `can_withdraw`) read this very function.
            self.assertFalse(services.can_move(self.batch, ProduceBatch.Status.PUBLISHED,
                                               outsider))
            self.assertFalse(services.can_manage(self.batch, None))

    def test_an_administrator_may_publish_and_withdraw_for_oversight(self):
        admin = client_for(make_user("flow_admin2", is_staff=True))
        self.assertEqual(admin.post(f"{self.url}publish/", {}, format="json").status_code, 200)
        self.assertEqual(admin.post(f"{self.url}withdraw/", {}, format="json").status_code, 200)


class PassportProvenanceTests(TestCase):
    """§6: every journey entry says who typed it, and "checked" only exists if it happened.

    The point of these tests is that the passport cannot overstate itself in either direction:
    a stage a farmer typed is never displayed as though AgriSathi verified it, an administrator's
    check is a real stored stamp with a name behind it, and the public page carries the fact of a
    check without carrying the checker's identity or their words.
    """

    def setUp(self):
        cache.clear()
        self.farmer = make_user("pass_farmer")
        self.admin = make_user("pass_admin", is_staff=True)
        self.outsider = make_user("pass_outsider")
        self.client_api = client_for(self.farmer)
        self.admin_client = client_for(self.admin)
        self.batch = live_batch(self.farmer)
        self.event = make_event(self.batch, self.farmer)
        self.url = f"{BATCHES}{self.batch.id}/events/{self.event.id}/check/"

    def test_the_owner_reads_who_typed_each_stage(self):
        row = self.client_api.get(f"{BATCHES}{self.batch.id}/").data["events"][0]
        self.assertEqual(row["provenance"], services.PROVENANCE_FARMER)
        self.assertEqual(row["provenance_label"], "Entered by the farmer")
        self.assertFalse(row["checked"])
        self.assertIsNone(row["checked_on"])
        self.assertFalse(row["can_verify"])
        self.assertEqual(set(row), PRIVATE_EVENT_KEYS)

    def test_a_stage_an_administrator_typed_is_not_called_the_farmer_s(self):
        made_by_staff = services.record_event(batch_id=self.batch.pk, actor=self.admin,
                                               stage="stored", occurred_on=YESTERDAY,
                                               label="Weighed at the society")
        row = next(item for item in self.client_api.get(f"{BATCHES}{self.batch.id}/").data["events"]
                   if item["id"] == made_by_staff.pk)
        self.assertEqual(row["provenance"], services.PROVENANCE_STAFF)
        self.assertEqual(row["provenance_label"], "Entered by an AgriSathi administrator")
        self.assertEqual(row["recorded_by_name"], "pass_admin")

    def test_a_removed_account_leaves_the_entry_but_not_a_name(self):
        ghost = make_user("pass_ghost", is_staff=True)
        entered = services.record_event(batch_id=self.batch.pk, actor=ghost, stage="sold",
                                        occurred_on=YESTERDAY)
        entered.recorded_by.delete()
        entered.refresh_from_db()
        self.assertIsNone(entered.recorded_by)
        self.assertEqual(services.event_provenance(entered, self.batch),
                         services.PROVENANCE_UNATTRIBUTED)
        self.assertEqual(
            services.PROVENANCE_LABELS[services.event_provenance(entered, self.batch)],
            "Entered by an account that has since been removed")
        # The lot keeps its history: a stage nobody can be credited with is still shown, with
        # that said out loud rather than quietly dropped or blamed on the farmer.
        row = self.client_api.get(f"{BATCHES}{self.batch.id}/events/").data
        ghost_row = next(item for item in row if item["id"] == entered.pk)
        self.assertEqual(ghost_row["provenance"], services.PROVENANCE_UNATTRIBUTED)
        self.assertIsNone(ghost_row["recorded_by_name"])

    def test_only_an_administrator_may_record_a_check(self):
        with self.assertRaises(PermissionDenied):
            services.verify_event(event_id=self.event.pk, actor=self.farmer)
        with self.assertRaises(PermissionDenied):
            services.verify_event(event_id=self.event.pk, actor=buyer_only("pass_buyer"))
        with self.assertRaises(PermissionDenied):
            services.clear_event_check(event_id=self.event.pk, actor=self.farmer)
        self.event.refresh_from_db()
        self.assertIsNone(self.event.verified_at)

    def test_an_administrators_check_is_a_stamp_a_note_and_a_name(self):
        started = timezone.now()
        event = services.verify_event(event_id=self.event.pk, actor=self.admin,
                                      batch=self.batch, note="  Compared with the weighment slip.  ")
        self.assertEqual(event.verified_by, self.admin)
        self.assertGreaterEqual(event.verified_at, started)
        self.assertEqual(event.verification_note, "Compared with the weighment slip.")
        self.assertTrue(event.is_checked)
        self.assertIn("checked by AgriSathi", str(event))
        # Re-checking replaces the position rather than stacking a history of them.
        later = services.verify_event(event_id=event.pk, actor=self.admin, batch=self.batch,
                                      note="Second look: same slip, same figure.")
        self.assertGreaterEqual(later.verified_at, event.verified_at)
        self.assertEqual(later.verification_note, "Second look: same slip, same figure.")

    def test_a_check_can_be_taken_off_an_entry_again(self):
        services.verify_event(event_id=self.event.pk, actor=self.admin, batch=self.batch,
                              note="Looks right.")
        event = services.clear_event_check(event_id=self.event.pk, actor=self.admin,
                                           batch=self.batch)
        self.assertFalse(event.is_checked)
        self.assertIsNone(event.verified_by)
        self.assertEqual(event.verification_note, "")

    def test_the_endpoint_answers_the_farmer_without_confirming_anything(self):
        self.assertEqual(APIClient().post(self.url, {}, format="json").status_code, 401)
        refused = self.client_api.post(self.url, {"note": "I checked my own story."},
                                       format="json")
        self.assertEqual(refused.status_code, 403, refused.data)
        self.assertEqual(refused.data["error"]["code"], "verification_not_permitted")
        self.assertIn("Only an AgriSathi administrator", refused.data["error"]["message"])
        buyer = client_for(buyer_only("pass_buyer2"))
        response = buyer.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(response.data["error"]["code"], "workspace_not_granted")
        self.event.refresh_from_db()
        self.assertIsNone(self.event.verified_at)

    def test_a_check_cannot_be_aimed_at_another_lot_or_another_farmer_s_lot(self):
        theirs = make_batch(self.outsider)
        their_event = make_event(theirs, self.outsider)
        # A farmer reaching for somebody else's lot gets the same 404 every other surface gives.
        response = self.client_api.post(
            f"{BATCHES}{theirs.id}/events/{their_event.id}/check/", {}, format="json")
        self.assertEqual(response.status_code, 404, response.data)
        self.assertEqual(their_event.verified_at, None)
        # An administrator may, because oversight of any lot is what the workspace is for.
        response = self.admin_client.post(
            f"{BATCHES}{theirs.id}/events/{their_event.id}/check/",
            {"note": "Cross-checked with the society record."}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["checked"])
        # An event id from another lot, against a lot this caller can see, names the mismatch.
        response = self.admin_client.post(
            f"{BATCHES}{self.batch.id}/events/{their_event.id}/check/", {}, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("event", response.data["error"]["errors"])

    def test_a_check_writes_the_stamp_and_touches_nothing_else(self):
        before = self.batch.events.get().label
        response = self.admin_client.post(self.url, {"note": "Weighment matches."},
                                          format="json")
        self.assertEqual(response.status_code, 200, response.data)
        event = self.batch.events.get()
        self.assertEqual(event.label, before)
        self.assertEqual(event.stage, BatchEvent.Stage.HARVESTED)
        self.assertEqual(event.occurred_on, YESTERDAY)
        self.assertEqual(response.data["verified_by_name"], "pass_admin")
        self.assertTrue(response.data["can_verify"])
        self.assertEqual(set(response.data), PRIVATE_EVENT_KEYS)
        # A note longer than the column is refused before anything is written.
        with self.assertRaises(ValidationError):
            services.verify_event(event_id=event.pk, actor=self.admin, batch=self.batch,
                                  note="x" * 201)

    def test_the_public_page_shows_the_check_but_never_the_checker(self):
        services.verify_event(event_id=self.event.pk, actor=self.admin, batch=self.batch,
                              note="Compared with the weighment slip - 9876543210 was on it.")
        self.event.refresh_from_db()
        response = APIClient().get(f"/api/v1/traceability/public/{self.batch.public_code}/")
        self.assertEqual(response.status_code, 200, response.data)
        row = response.data["events"][0]
        self.assertEqual(set(row), EVENT_KEYS)
        self.assertEqual(row["provenance"], services.PROVENANCE_FARMER)
        self.assertTrue(row["checked"])
        self.assertIsNotNone(row["checked_on"])
        self.assertEqual(response.data["checked_stages"], 1)
        self.assertIn("not a lab test", response.data["verification_meaning"])
        body = body_of(response)
        for forbidden in ("pass_admin", "recorded_by", "verified_by", "weighment slip",
                          "9876543210"):
            self.assertNotIn(forbidden, body, forbidden)

    def test_a_lot_nobody_checked_says_so_and_counts_zero(self):
        response = APIClient().get(f"/api/v1/traceability/public/{self.batch.public_code}/")
        self.assertEqual(response.data["checked_stages"], 0)
        self.assertFalse(response.data["events"][0]["checked"])

    def test_field_provenance_names_the_source_of_every_figure_a_verifier_sees(self):
        rows = {row["key"]: row for row in services.field_provenance(self.batch)}
        self.assertEqual(rows["crop_name"]["source"], services.SOURCE_FARMER)
        self.assertEqual(rows["public_code"]["source"], services.SOURCE_SYSTEM)
        self.assertEqual(rows["published_at"]["source"], services.SOURCE_SYSTEM)
        self.assertEqual(rows["quantity_band"]["source"], services.SOURCE_SYSTEM)
        self.assertEqual(rows["farmer_name"]["source"], services.SOURCE_PROFILE)
        # The band and the code always exist; a blank variety is admitted as blank.
        bare = make_batch(self.farmer, crop_name="Okra", variety="",
                          grade=ProduceBatch.Grade.UNGRADED, moisture_percent=None,
                          packaging="")
        bare_rows = {row["key"]: row for row in services.field_provenance(bare)}
        self.assertEqual(bare_rows["variety"]["source"], services.SOURCE_NOT_RECORDED)
        self.assertEqual(bare_rows["grade"]["source"], services.SOURCE_NOT_RECORDED)
        self.assertEqual(bare_rows["moisture_percent"]["source"], services.SOURCE_NOT_RECORDED)
        self.assertEqual(bare_rows["packaging"]["source"], services.SOURCE_NOT_RECORDED)
        self.assertEqual(bare_rows["location_label"]["source"], services.SOURCE_NOT_RECORDED)
        self.assertEqual(bare_rows["published_at"]["source"], services.SOURCE_NOT_RECORDED)
        self.assertEqual(bare_rows["crop_name"]["source"], services.SOURCE_FARMER)

    def test_the_provenance_vocabulary_is_closed_and_labelled(self):
        self.assertEqual(services.PROVENANCE_VALUES, list(services.PROVENANCE_LABELS))
        self.assertEqual(set(services.SOURCE_LABELS), {services.SOURCE_FARMER,
                                                      services.SOURCE_SYSTEM,
                                                      services.SOURCE_PROFILE,
                                                      services.SOURCE_FARM,
                                                      services.SOURCE_NOT_RECORDED})
        for phrase in ("certif", "guarantee", "lab test", "inspection"):
            self.assertIn(phrase, services.VERIFICATION_MEANING.lower(), phrase)
        # The one sentence about a check says what is *not* claimed, in every surface that shows
        # it, so a reader cannot take "checked" for "tested".
        self.assertIn("not a lab test", services.VERIFICATION_MEANING)

    def test_the_dashboard_counts_checked_stages_over_the_caller_s_own_lots(self):
        services.verify_event(event_id=self.event.pk, actor=self.admin, batch=self.batch)
        theirs = live_batch(self.outsider)
        make_event(theirs, self.outsider)
        metrics = {row["key"]: row for row in
                   self.client_api.get(SUMMARY).data["metrics"]}
        self.assertEqual(metrics["checked_events"]["value"], 1)
        self.assertEqual(metrics["journey_events"]["value"], 1)
        fresh = {row["key"]: row for row in
                 client_for(make_user("pass_fresh")).get(SUMMARY).data["metrics"]}
        self.assertEqual(fresh["checked_events"]["value"], 0)

    def test_the_journey_list_and_the_batch_detail_agree_on_provenance(self):
        services.verify_event(event_id=self.event.pk, actor=self.admin, batch=self.batch,
                              note="Weighment matches.")
        listed = self.client_api.get(f"{BATCHES}{self.batch.id}/events/").data
        detail = self.client_api.get(f"{BATCHES}{self.batch.id}/").data
        inline = detail["events"]
        self.assertEqual(detail["verified_stages"], 1)
        self.assertEqual(detail["verification_meaning"], services.VERIFICATION_MEANING)
        self.assertEqual(listed, inline)
        self.assertTrue(listed[0]["checked"])
        self.assertEqual(listed[0]["verified_by_name"], "pass_admin")
        # The POST response is the same shape, so the page can append the row it just added.
        created = post(self.client_api, f"{BATCHES}{self.batch.id}/events/",
                       {"stage": "graded", "occurred_on": TODAY.isoformat()})
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(set(created.data), PRIVATE_EVENT_KEYS)
        self.assertEqual(created.data["provenance"], services.PROVENANCE_FARMER)
        self.assertFalse(created.data["checked"])


class JourneyEventTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("event_farmer")
        self.other = make_user("event_other")
        self.client_api = client_for(self.farmer)
        self.batch = make_batch(self.farmer)
        self.events = f"{BATCHES}{self.batch.id}/events/"

    def test_the_journey_is_recorded_against_the_lot_in_the_url(self):
        response = post(self.client_api, self.events, {
            "stage": BatchEvent.Stage.SOWN, "occurred_on": (YESTERDAY - timedelta(days=90)).isoformat(),
            "label": "Seed bed prepared", "note": "Ten kilos of treated seed."})
        self.assertEqual(response.status_code, 201, response.data)
        event = BatchEvent.objects.get()
        self.assertEqual(event.batch, self.batch)
        self.assertEqual(event.recorded_by, self.farmer)
        self.assertEqual(event.label, "Seed bed prepared")
        self.assertEqual(response.data["stage_display"], "Sown")
        self.assertEqual(response.data["batch"], self.batch.id)

    def test_a_body_cannot_choose_the_batch_or_the_recorder(self):
        foreign = make_batch(self.other)
        response = post(self.client_api, self.events, {
            "stage": "stored", "occurred_on": YESTERDAY.isoformat(), "batch": foreign.id,
            "recorded_by": self.other.id, "id": 999})
        self.assertEqual(response.status_code, 201, response.data)
        event = BatchEvent.objects.get()
        self.assertEqual(event.batch, self.batch)
        self.assertEqual(event.recorded_by, self.farmer)
        self.assertEqual(foreign.events.count(), 0)

    def test_the_timeline_is_ordered_oldest_first_on_both_surfaces(self):
        for stage, offset in (("sown", 90), ("planted", 80), ("harvested", 1), ("graded", 0)):
            make_event(self.batch, self.farmer, stage=stage,
                       occurred_on=YESTERDAY - timedelta(days=offset), label=stage)
        rows = self.client_api.get(self.events).data
        self.assertEqual([row["stage"] for row in rows], ["sown", "planted", "harvested",
                                                          "graded"])
        detail = self.client_api.get(f"{BATCHES}{self.batch.id}/").data
        self.assertEqual([row["stage"] for row in detail["events"]],
                         [row["stage"] for row in rows])

    def test_every_documented_stage_is_offered_and_nothing_else_is_accepted(self):
        for stage in BatchEvent.Stage.values:
            response = post(self.client_api, self.events, {
                "stage": stage, "occurred_on": YESTERDAY.isoformat()})
            self.assertEqual(response.status_code, 201, f"{stage}: {response.data}")
        response = post(self.client_api, self.events, {"stage": "blessed",
                                                       "occurred_on": YESTERDAY.isoformat()})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("stage", response.data["error"]["errors"])

    def test_a_stage_needs_a_date_and_that_date_cannot_be_in_the_future(self):
        response = post(self.client_api, self.events, {"stage": "sold"})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("occurred_on", response.data["error"]["errors"])
        response = post(self.client_api, self.events, {
            "stage": "sold", "occurred_on": (TODAY + timedelta(days=5)).isoformat()})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("future", str(response.data["error"]["errors"]["occurred_on"]))
        self.assertEqual(BatchEvent.objects.count(), 0)
        with self.assertRaises(ValidationError):
            services.record_event(batch_id=self.batch.pk, actor=self.farmer, stage="sold",
                                  occurred_on=TODAY + timedelta(days=1))

    def test_a_stranger_has_no_events_surface_and_anonymity_is_refused(self):
        self.assertEqual(client_for(self.other).get(self.events).status_code, 404)
        self.assertEqual(post(client_for(self.other), self.events,
                              {"stage": "sold", "occurred_on": YESTERDAY.isoformat()})
                         .status_code, 404)
        self.assertEqual(APIClient().get(self.events).status_code, 401)
        response = post(client_for(buyer_only("event_buyer")), self.events,
                        {"stage": "sold", "occurred_on": YESTERDAY.isoformat()})
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(response.data["error"]["code"], "workspace_not_granted")
        self.assertEqual(BatchEvent.objects.count(), 0)

    def test_the_farmer_workspace_is_needed_for_every_write_here(self):
        buyer = client_for(buyer_only("event_buyer2"))
        urls = [(self.events, {"stage": "sold", "occurred_on": YESTERDAY.isoformat()}),
                (f"{BATCHES}{self.batch.id}/publish/", {})]
        for url, payload in urls:
            response = post(buyer, url, payload)
            self.assertEqual(response.status_code, 403, f"{url}: {response.data}")
            self.assertEqual(response.data["error"]["code"], "workspace_not_granted")
        self.assertEqual(BatchEvent.objects.count(), 0)
        self.assertEqual(self.batch.status, ProduceBatch.Status.DRAFT)


class QrEndpointTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("qr_farmer")
        self.client_api = client_for(self.farmer)
        self.batch = make_batch(self.farmer)
        self.qr = f"{BATCHES}{self.batch.id}/qr/"

    def test_svg_is_the_default_and_carries_the_verification_url(self):
        response = self.client_api.get(self.qr)
        self.assertEqual(response.status_code, 200, body_of(response))
        self.assertEqual(response["Content-Type"], "image/svg+xml")
        self.assertEqual(response["Content-Disposition"],
                         f'inline; filename="agrisathi-{self.batch.public_code}.svg"')
        text = body_of(response)
        self.assertIn("<svg", text)
        self.assertIn("<?xml", text)
        self.assertGreater(len(text), 200)
        # Same URL, same picture: the QR is a rendering of qr_target and nothing else.
        again = self.client_api.get(self.qr)
        self.assertEqual(again.content, response.content)

    def test_png_is_real_png_bytes(self):
        response = self.client_api.get(self.qr, {"format": "png"})
        self.assertEqual(response.status_code, 200, body_of(response))
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(response.content[:8], b"\x89PNG\r\n\x1a\n")
        self.assertTrue(response.content.endswith(b"IEND\xaeB`\x82"))

    def test_two_lots_do_not_share_a_picture(self):
        other = make_batch(self.farmer, crop_name="Okra")
        first = self.client_api.get(self.qr).content
        second = self.client_api.get(f"{BATCHES}{other.id}/qr/").content
        self.assertNotEqual(first, second)

    def test_format_is_an_allowlist_and_download_is_an_option(self):
        response = self.client_api.get(self.qr, {"format": "gif"})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("format", response.data["error"]["errors"])
        response = self.client_api.get(self.qr, {"format": "SVG", "download": "1"})
        self.assertEqual(response.status_code, 200, body_of(response))
        self.assertIn("attachment", response["Content-Disposition"])
        with self.assertRaises(ValidationError):
            services.make_qr_image(self.batch, "tiff")

    def test_the_picture_is_not_public_and_a_stranger_s_lot_is_a_404(self):
        self.assertEqual(APIClient().get(self.qr).status_code, 401)
        stranger = make_user("qr_stranger")
        self.assertEqual(client_for(stranger).get(self.qr).status_code, 404)
        admin = make_user("qr_admin", is_staff=True)
        self.assertEqual(client_for(admin).get(self.qr).status_code, 200)

    def test_a_draft_lot_still_renders_because_a_label_is_printed_before_publishing(self):
        self.assertEqual(self.batch.status, ProduceBatch.Status.DRAFT)
        self.assertEqual(self.client_api.get(self.qr, {"format": "png"}).status_code, 200)

    def test_service_returns_bytes_content_type_and_filename(self):
        payload, content_type, filename = services.make_qr_image(self.batch, "svg")
        self.assertIsInstance(payload, bytes)
        self.assertEqual(content_type, "image/svg+xml")
        self.assertEqual(filename, f"agrisathi-{self.batch.public_code}.svg")
        self.assertGreater(len(io.BytesIO(payload).read()), 0)


class PublicVerificationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("pub_farmer", email="asha.farmer@example.com")
        self.farmer.first_name = "Asha"
        self.farmer.last_name = "Pawar"
        self.farmer.save()
        self.farmer.profile.phone = "9876543210"
        self.farmer.profile.location = "House no 7, MG Road"
        self.farmer.profile.save()
        self.farm = make_farm(self.farmer)
        self.anon = APIClient()

    def publish(self, **overrides):
        return live_batch(self.farmer, farm=self.farm, **overrides)

    def path(self, code):
        return f"/api/v1/traceability/public/{code}/"

    def test_a_published_lot_opens_with_no_credentials_at_all(self):
        batch = self.publish()
        response = self.anon.get(self.path(batch.public_code))
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["crop_name"], "Onion")
        self.assertEqual(response.data["variety"], "Nashik Red")
        self.assertEqual(response.data["harvest_date"], YESTERDAY.isoformat())
        self.assertEqual(response.data["grade"], "a")
        self.assertEqual(response.data["grade_display"], "Grade A")
        self.assertEqual(response.data["quantity_band"], "10 to 50 quintals")
        self.assertEqual(response.data["farmer_name"], "Asha Pawar")
        self.assertEqual(response.data["public_code"], batch.public_code)

    def test_the_code_works_in_any_case_and_when_padded_with_space(self):
        batch = self.publish()
        for candidate in (batch.public_code, batch.public_code.lower(),
                          f"  {batch.public_code} ", f" {batch.public_code.lower()}  "):
            response = self.anon.get(self.path(quote(candidate, safe="")))
            self.assertEqual(response.status_code, 200, f"{candidate}: {body_of(response)}")
        self.assertEqual(BatchScan.objects.count(), 4)

    def test_a_whole_scanned_url_or_a_pasted_blob_reduces_to_the_code(self):
        """The forms a phone hands back belong to the lookup, which takes a query parameter."""
        batch = self.publish()
        for candidate in (f"/verify/{batch.public_code.lower()}/",
                          settings.TRACE_PUBLIC_BASE_URL + "/verify/" + batch.public_code,
                          f"{batch.public_code}?src=label", f" {batch.public_code} ",
                          f"{batch.public_code}#ref"):
            response = APIClient().get(LOOKUP, {"code": candidate})
            self.assertEqual(response.status_code, 200, f"{candidate}: {response.data}")
            self.assertTrue(response.data["success"], candidate)
            self.assertEqual(response.data["results"][0]["public_code"], batch.public_code)

    def test_a_draft_lot_is_not_found(self):
        batch = make_batch(self.farmer, farm=self.farm)
        response = self.anon.get(self.path(batch.public_code))
        self.assertEqual(response.status_code, 404, response.data)
        self.assertEqual(response.data["error"]["code"], "batch_not_found")
        self.assertEqual(BatchScan.objects.count(), 0)

    def test_a_withdrawn_lot_stops_resolving_and_ad_nothing_about_itself(self):
        batch = self.publish()
        self.assertEqual(self.anon.get(self.path(batch.public_code)).status_code, 200)
        client_for(self.farmer).post(f"{BATCHES}{batch.id}/withdraw/", {}, format="json")
        response = self.anon.get(self.path(batch.public_code))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["error"]["code"], "batch_not_found")
        self.assertNotIn("withdrawn", body_of(response))
        self.assertNotIn("draft", body_of(response))
        # An unknown code reads identically, which is the point.
        unknown = self.anon.get(self.path("AGT-AAAAAAAAAA"))
        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(body_of(unknown), body_of(response))

    def test_an_empty_or_garbage_code_is_refused_without_a_lookup(self):
        # A code that carries no characters at all is a 400 before any query runs; a blank
        # segment reaches the same branch once it has been normalised.
        response = self.anon.get(self.path(quote("   ", safe="")))
        self.assertEqual(response.status_code, 400, body_of(response))
        self.assertEqual(response.data["error"]["code"], "code_required")
        self.assertEqual(BatchScan.objects.count(), 0)
        # The lookup never 500s on rubbish either: it answers "no match" with the reason.
        for junk in ("", "   ", "nope", "AGT-", "x" * (services.MAX_CODE_LENGTH + 1)):
            response = APIClient().get(LOOKUP, {"code": junk})
            self.assertEqual(response.status_code, 200, f"{junk}: {response.data}")
            self.assertFalse(response.data["success"], junk)
            self.assertEqual(response.data["matched"], 0, junk)
        # An unknown code in the path is the same 404 a draft or a withdrawn lot gives.
        self.assertEqual(self.anon.get(self.path("nope")).status_code, 404)
        self.assertEqual(BatchScan.objects.count(), 0)

    def test_no_private_field_or_literal_ever_reaches_the_public_body(self):
        batch = self.publish(notes="Sold at the Thursday market for Rs 2400 per quintal.")
        response = self.anon.get(self.path(batch.public_code))
        data = response.data
        body = body_of(response)
        self.assertEqual(set(data), PUBLIC_KEYS)
        for forbidden in ("phone", "email", "latitude", "longitude", "owner", "farmer",
                          "id", "listing", "notes", "moisture_percent", "packaging",
                          "quantity_quintal", "location", "address", "status"):
            self.assertNotIn(forbidden, data, forbidden)
        for literal in ("9876543210", "asha.farmer@example.com", "20.123456", "73.765432",
                        "House no 7", "2400", batch.notes):
            self.assertNotIn(literal, body, literal)

    def test_the_serializer_and_the_payload_cannot_drift_apart(self):
        batch = self.publish()
        payload = services.public_payload(batch)
        self.assertEqual(set(payload), PUBLIC_KEYS - {"success"})
        self.assertEqual(set(PublicBatchSerializer().get_fields()), set(payload))
        # Every declared field is actually rendered, so nothing is silently dropped.
        self.assertEqual(set(PublicBatchSerializer(payload).data), set(payload))

    def test_location_and_contact_are_two_separate_opt_ins(self):
        quiet = self.publish()
        data = self.anon.get(self.path(quiet.public_code)).data
        self.assertIsNone(data["location_label"])
        self.assertIsNone(data["contact_label"])
        self.assertFalse(data["share_location"])
        self.assertFalse(data["share_contact"])

        talkative = self.publish(crop_name="Wheat", public_code="AGT-WHEATWHEAT",
                                 share_location=True, share_contact=True)
        data = self.anon.get(self.path(talkative.public_code)).data
        self.assertTrue(data["share_location"])
        self.assertEqual(data["location_label"], "Kadane, Nashik, Maharashtra")
        self.assertIn("AgriSathi", data["contact_label"])
        # Coarse only: the address the farmer wrote on the farm never appears.
        self.assertNotIn("House no 7", body_of(self.anon.get(self.path(talkative.public_code))))
        self.assertNotIn("9876543210", body_of(self.anon.get(self.path("AGT-WHEATWHEAT"))))

    def test_the_journey_shows_in_order_without_any_account_names(self):
        batch = self.publish()
        make_event(batch, self.farmer, stage="sown",
                   occurred_on=YESTERDAY - timedelta(days=100), label="Seed bed")
        make_event(batch, self.farmer, stage="harvested", occurred_on=YESTERDAY,
                   label="Cut at dawn")
        response = self.anon.get(self.path(batch.public_code))
        rows = response.data["events"]
        self.assertEqual([row["stage_display"] for row in rows], ["Sown", "Harvested"])
        self.assertEqual(set(rows[0]), EVENT_KEYS)
        self.assertNotIn("pub_farmer", body_of(response))
        self.assertNotIn("recorded_by", body_of(response))

    def test_a_lot_with_no_stages_says_so_instead_of_inventing_one(self):
        batch = self.publish()
        data = self.anon.get(self.path(batch.public_code)).data
        self.assertEqual(data["events"], [])

    def test_the_public_surface_never_reads_the_visitor_s_credentials(self):
        batch = self.publish()
        other = make_user("pub_visitor")
        response = client_for(other).get(self.path(batch.public_code))
        self.assertEqual(response.status_code, 200, response.data)
        scan = BatchScan.objects.get()
        self.assertIsNone(scan.user_id)  # a verification is never attributed to who was signed in

    def test_a_stale_token_does_not_break_a_verification(self):
        batch = self.publish()
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer not.a.real.token")
        response = client.get(self.path(batch.public_code))
        self.assertEqual(response.status_code, 200, body_of(response))


class ScanRecordingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("scan_farmer")
        self.batch = live_batch(self.farmer)
        self.path = f"/api/v1/traceability/public/{self.batch.public_code}/"

    def test_every_public_look_is_counted_once(self):
        for _ in range(3):
            self.assertEqual(APIClient().get(self.path).status_code, 200)
        self.assertEqual(BatchScan.objects.filter(batch=self.batch).count(), 3)
        self.assertEqual(client_for(self.farmer).get(f"{BATCHES}{self.batch.id}/").data
                         ["scan_count"], 3)

    def test_a_scan_row_holds_no_identity_of_its_own(self):
        services.record_scan(batch=self.batch)
        fields = {field.name for field in BatchScan._meta.get_fields()}
        self.assertEqual(fields, {"id", "batch", "user", "created_at"})
        scan = BatchScan.objects.get()
        for forbidden in ("ip", "ip_address", "user_agent", "agent", "referer", "referrer",
                          "fingerprint", "device", "latitude", "longitude", "geolocation"):
            self.assertNotIn(forbidden, fields, forbidden)
            self.assertFalse(hasattr(scan, forbidden), forbidden)
        self.assertIsNone(scan.user_id)
        self.assertIsNotNone(scan.created_at)

    def test_a_signed_in_view_may_be_attached_by_the_service_but_the_endpoint_never_does(self):
        visitor = make_user("scan_visitor")
        services.record_scan(batch=self.batch, user=visitor)
        self.assertEqual(BatchScan.objects.filter(user=visitor).count(), 1)
        APIClient().get(self.path)
        self.assertEqual(BatchScan.objects.filter(user__isnull=True).count(), 1)

    def test_only_a_published_lot_is_ever_counted(self):
        draft = make_batch(self.farmer)
        APIClient().get(f"/api/v1/traceability/public/{draft.public_code}/")
        self.assertEqual(BatchScan.objects.filter(batch=draft).count(), 0)

    def test_the_string_of_a_scan_names_no_person_for_anonymous_views(self):
        scan = services.record_scan(batch=self.batch)
        self.assertIn("anonymous visitor", str(scan))
        self.assertIn("scan_farmer", str(services.record_scan(batch=self.batch,
                                                              user=self.farmer)))


class LookupTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("look_farmer")
        self.batch = live_batch(self.farmer)

    def test_a_live_code_answers_with_the_page_it_points_at(self):
        response = APIClient().get(LOOKUP, {"code": self.batch.public_code.lower()})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["code"], self.batch.public_code)
        self.assertEqual(response.data["matched"], 1)
        row = response.data["results"][0]
        self.assertEqual(set(row), {"public_code", "crop_name", "variety", "grade",
                                    "grade_display", "harvest_date", "farmer_name",
                                    "qr_target"})
        self.assertEqual(row["qr_target"], services.qr_target(self.batch))
        self.assertIsNone(response.data["reason"])

    def test_a_draft_or_withdrawn_or_unknown_code_matches_nothing(self):
        draft = make_batch(self.farmer)
        for code in (draft.public_code, "AGT-AAAAAAAAAA", "", "   ", "not a code"):
            response = APIClient().get(LOOKUP, {"code": code})
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["matched"], 0, code)
            self.assertEqual(response.data["results"], [])
            self.assertTrue(response.data["reason"])
        # A withdrawn lot is indistinguishable from one that was never issued.
        services.withdraw_batch(batch_id=self.batch.pk, actor=self.farmer)
        response = APIClient().get(LOOKUP, {"code": self.batch.public_code})
        self.assertEqual(response.data["matched"], 0)
        self.assertIn("never published", response.data["reason"])

    def test_lookup_does_not_count_a_view_and_leaks_no_private_key(self):
        response = APIClient().get(LOOKUP, {"code": self.batch.public_code})
        self.assertEqual(BatchScan.objects.count(), 0)
        for forbidden in ("phone", "email", "latitude", "owner", "notes", "id",
                         "quantity_quintal", "location"):
            self.assertNotIn(forbidden, response.data["results"][0])

    def test_a_lookup_result_resolves_through_the_public_endpoint(self):
        code = APIClient().get(LOOKUP, {"code": self.batch.public_code}).data["results"][0]["public_code"]
        response = APIClient().get(f"/api/v1/traceability/public/{code}/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["crop_name"], "Onion")

    def test_the_anon_surface_answers_the_same_whatever_the_caller_is(self):
        admin = client_for(make_user("look_admin", is_staff=True))
        buyer = client_for(buyer_only("look_buyer"))
        for client in (APIClient(), admin, buyer):
            response = client.get(LOOKUP, {"code": self.batch.public_code})
            self.assertEqual(response.status_code, 200, response.data)
            self.assertEqual(response.data["matched"], 1)


class SummaryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("sum_farmer")
        self.other = make_user("sum_other")
        self.client_api = client_for(self.farmer)

    def metrics(self, client=None):
        return {row["key"]: row for row in (client or self.client_api).get(SUMMARY).data
                ["metrics"]}

    def test_metric_keys_are_the_stated_list_and_an_empty_account_is_honest_zeros(self):
        response = self.client_api.get(SUMMARY)
        self.assertEqual(response.status_code, 200, response.data)
        payload = response.data
        self.assertEqual([row["key"] for row in payload["metrics"]],
                         [key for key, _label in services.METRIC_LABELS])
        metrics = self.metrics()
        for key in ("batches_on_file", "published_batches", "draft_batches",
                    "withdrawn_batches", "journey_events", "batch_views", "lots_viewed",
                    "published_quantity_quintal", "ungraded_batches", "avg_events_per_published_lot"):
            value = metrics[key]["value"]
            self.assertEqual(value, 0 if key != "avg_events_per_published_lot" else None, key)
        self.assertIsNone(metrics["avg_events_per_published_lot"]["value"])
        self.assertIsNone(metrics["last_verified_on"]["value"])
        self.assertIn("avg_events_per_published_lot", payload["reason"])
        self.assertIn("last_verified_on", payload["reason"])
        self.assertEqual(payload["recent"], [])
        self.assertEqual(payload["link"], services.TRACE_LINK)
        self.assertEqual(payload["scope"], "your own batches")
        for row in payload["metrics"]:
            self.assertEqual(set(row), {"key", "label", "value", "hint"})

    def test_every_figure_is_this_account_s_own_rows(self):
        mine = live_batch(self.farmer, quantity_quintal=Decimal("60.000"),
                          grade=ProduceBatch.Grade.UNGRADED, share_location=True)
        make_event(mine, self.farmer)
        make_event(mine, self.farmer, stage="graded", occurred_on=TODAY)
        theirs = live_batch(self.other, quantity_quintal=Decimal("900.000"))
        services.record_scan(batch=theirs)
        services.record_scan(batch=mine)
        services.record_scan(batch=mine)
        make_batch(self.farmer, crop_name="Okra", harvest_date=YESTERDAY)

        metrics = self.metrics()
        self.assertEqual(metrics["batches_on_file"]["value"], 2)
        self.assertEqual(metrics["published_batches"]["value"], 1)
        self.assertEqual(metrics["draft_batches"]["value"], 1)
        self.assertEqual(metrics["withdrawn_batches"]["value"], 0)
        self.assertEqual(metrics["journey_events"]["value"], 2)
        self.assertEqual(metrics["batch_views"]["value"], 2)  # not theirs + 2
        self.assertEqual(metrics["lots_viewed"]["value"], 1)
        self.assertEqual(metrics["published_quantity_quintal"]["value"], 60.0)
        self.assertEqual(metrics["ungraded_batches"]["value"], 1)
        self.assertEqual(metrics["location_shared_batches"]["value"], 1)
        self.assertEqual(metrics["contact_shared_batches"]["value"], 0)
        self.assertEqual(metrics["avg_events_per_published_lot"]["value"], 2.0)
        self.assertIsNotNone(metrics["last_verified_on"]["value"])
        # Every figure has real data behind it, so this account gets no `reason`.
        self.assertIsNone(self.client_api.get(SUMMARY).data["reason"])

    def test_an_average_over_no_published_lot_is_null_not_zero(self):
        make_batch(self.farmer)
        metrics = self.metrics()
        self.assertEqual(metrics["batches_on_file"]["value"], 1)
        self.assertIsNone(metrics["avg_events_per_published_lot"]["value"])
        self.assertIn("no published lot to average",
                      metrics["avg_events_per_published_lot"]["hint"])
        make_batch(self.farmer, crop_name="Okra")
        services.publish_batch(batch_id=ProduceBatch.objects.filter(
            farmer=self.farmer, crop_name="Okra").first().pk, actor=self.farmer)
        metrics = self.metrics()
        self.assertEqual(metrics["avg_events_per_published_lot"]["value"], 0.0)
        self.assertIsNone(metrics["last_verified_on"]["value"])

    def test_the_recent_list_is_the_five_newest_own_lots_with_their_verify_targets(self):
        for offset in range(6):
            make_batch(self.farmer, crop_name=f"Lot {offset}")
        live_batch(self.farmer, crop_name="Live one")
        make_batch(self.other, crop_name="Not mine")
        rows = self.client_api.get(SUMMARY).data["recent"]
        self.assertEqual(len(rows), services.FOCUS_LIMIT)
        newest = list(ProduceBatch.objects.filter(farmer=self.farmer)
                      .order_by("-created_at", "-id")[:services.FOCUS_LIMIT])
        self.assertEqual([row["public_code"] for row in rows],
                         [batch.public_code for batch in newest])
        self.assertEqual(rows[0]["crop_name"], "Live one")
        self.assertEqual({row["crop_name"] for row in rows},
                         {"Live one", "Lot 5", "Lot 4", "Lot 3", "Lot 2"})
        self.assertEqual(set(rows[0]), {"id", "public_code", "crop_name", "status",
                                        "status_display", "grade", "harvest_date", "scan_count",
                                        "qr_target", "label", "hint", "to"})
        self.assertTrue(all(row["to"] == services.TRACE_LINK for row in rows))
        self.assertIn("Published", rows[0]["hint"])
        self.assertEqual(rows[0]["qr_target"], services.qr_target(
            ProduceBatch.objects.get(crop_name="Live one")))
        # Somebody else's lot is never in this list, whatever its date.
        self.assertNotIn("Not mine", {row["crop_name"] for row in rows})

    def test_the_summary_needs_a_sign_in_and_a_buyer_sees_their_own_emptiness(self):
        self.assertEqual(APIClient().get(SUMMARY).status_code, 401)
        metrics = self.metrics(client_for(buyer_only("sum_buyer")))
        self.assertEqual(metrics["batches_on_file"]["value"], 0)

    def test_the_service_is_callable_without_the_http_layer(self):
        payload = services.summary(self.farmer)
        self.assertEqual(payload["scope"], "your own batches")
        self.assertIsInstance(payload["generated_at"], type(timezone.now()))


class ModelAndAdminSurfaceTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("model_farmer")

    def test_the_batch_string_and_related_names_are_the_ones_the_pages_use(self):
        batch = make_batch(self.farmer)
        self.assertEqual(str(batch), f"{batch.public_code} - Onion (model_farmer)")
        self.assertEqual(self.farmer.produce_batches.count(), 1)
        farm = make_farm(self.farmer)
        make_batch(self.farmer, farm=farm)
        self.assertEqual(farm.produce_batches.count(), 1)

    def test_deleting_the_farmer_row_or_the_farm_keeps_the_trace_readable(self):
        farm = make_farm(self.farmer)
        listing = make_listing(self.farmer)
        batch = make_batch(self.farmer, farm=farm, listing=listing)
        farm.delete()
        listing.delete()
        batch.refresh_from_db()
        self.assertIsNone(batch.farm)
        self.assertIsNone(batch.listing)
        self.assertEqual(ProduceBatch.objects.count(), 1)
        # Cascade from the farmer: a closed account takes its lots and its scans with it.
        make_event(batch, self.farmer)
        services.record_scan(batch=batch)
        self.farmer.delete()
        self.assertEqual(ProduceBatch.objects.count(), 0)
        self.assertEqual(BatchEvent.objects.count(), 0)
        self.assertEqual(BatchScan.objects.count(), 0)

    def test_model_validators_hold_the_line_for_direct_row_writes(self):
        batch = make_batch(self.farmer, moisture_percent=Decimal("12"))
        batch.full_clean(exclude=["public_code"])
        batch.moisture_percent = Decimal("101")
        with self.assertRaises(Exception):
            batch.full_clean(exclude=["public_code"])
        batch.moisture_percent = None
        batch.quantity_quintal = Decimal("0")
        with self.assertRaises(Exception):
            batch.full_clean(exclude=["public_code"])

    def test_the_event_string_names_the_stage_and_the_lot(self):
        batch = make_batch(self.farmer)
        event = make_event(batch, self.farmer, stage="stored", label="Cold store")
        self.assertEqual(str(event), f"Stored on {YESTERDAY} for {batch.pk}")
        self.assertIn("trace", services.TRACE_LINK)

    def test_admin_registers_every_model_with_the_house_columns(self):
        from django.contrib import admin as django_admin

        from traceability.admin import (BatchEventAdmin, BatchScanAdmin, ProduceBatchAdmin)
        for model, model_admin in ((ProduceBatch, ProduceBatchAdmin),
                                   (BatchEvent, BatchEventAdmin),
                                   (BatchScan, BatchScanAdmin)):
            self.assertIn(model, django_admin.site._registry)
            self.assertTrue(model_admin.list_display, model)
            self.assertTrue(model_admin.list_filter, model)
            self.assertTrue(model_admin.search_fields, model)
        # Nobody may hand-write a scan, and the private columns stay out of the list view.
        self.assertFalse(django_admin.site._registry[BatchScan].has_add_permission(
            type("R", (), {"user": self.farmer})()))
        self.assertNotIn("notes", ProduceBatchAdmin.list_display)
        self.assertNotIn("location", ProduceBatchAdmin.list_display)


class WorkspaceSessionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("jwt_farmer")

    def test_a_real_jwt_session_walks_the_whole_flow(self):
        client = auth_client(self.farmer)
        farm = make_farm(self.farmer)
        created = client.post(BATCHES, {
            "crop_name": "Cotton", "quantity_quintal": "120.000",
            "harvest_date": YESTERDAY.isoformat(), "grade": "c", "farm": farm.id,
            "share_location": True}, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        url = f"{BATCHES}{created.data['id']}/"
        self.assertEqual(client.get(f"{url}qr/").status_code, 200)
        self.assertEqual(client.post(f"{url}events/", {"stage": "harvested",
                                                       "occurred_on": YESTERDAY.isoformat(),
                                                       "label": "Picked by hand"},
                                     format="json").status_code, 201)
        self.assertEqual(client.post(f"{url}publish/", {}, format="json").status_code, 200)
        code = created.data["public_code"]
        public = APIClient().get(f"/api/v1/traceability/public/{code}/")
        self.assertEqual(public.status_code, 200, public.data)
        self.assertEqual(public.data["crop_name"], "Cotton")
        self.assertEqual(public.data["location_label"], "Kadane, Nashik, Maharashtra")
        self.assertEqual(public.data["quantity_band"], "Over 100 quintals")
        self.assertEqual(public.data["events"][0]["label"], "Picked by hand")
        self.assertEqual(client.get(url).data["scan_count"], 1)
        self.assertEqual(self.metrics_of(client)["published_batches"]["value"], 1)

    def metrics_of(self, client):
        return {row["key"]: row for row in client.get(SUMMARY).data["metrics"]}

    def test_the_public_page_still_works_with_a_session_attached_and_without(self):
        """A verification never depends on, and never gets attributed to, who is signed in."""
        batch = live_batch(self.farmer)
        client = auth_client(self.farmer)
        self.assertEqual(client.get(f"{BATCHES}{batch.id}/").status_code, 200)
        signed_in = client.get(f"/api/v1/traceability/public/{batch.public_code}/")
        self.assertEqual(signed_in.status_code, 200, body_of(signed_in))
        scan = BatchScan.objects.get()
        self.assertIsNone(scan.user_id)  # the visitor's own session is not a verification record
        self.assertEqual(scan.batch, batch)
        signed_out = APIClient().get(f"/api/v1/traceability/public/{batch.public_code}/")
        self.assertEqual(signed_out.status_code, 200, body_of(signed_out))
        self.assertEqual(body_of(signed_out), body_of(signed_in))
        self.assertEqual(BatchScan.objects.count(), 2)
