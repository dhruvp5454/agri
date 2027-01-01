from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from schemes.models import DESCRIPTION_DISCLAIMER, Scheme
from schemes.serializers import DISCLAIMER


class BaseSchemeTest(TestCase):
    def setUp(self):
        # DRF throttling keeps counters in the cache; tests must not inherit them.
        cache.clear()
        self.anon = APIClient()
        self.staff_user = User.objects.create_user(
            "schemeofficer", "officer@example.com", "StrongPass!234", is_staff=True
        )
        self.farmer = User.objects.create_user("farmer", "f@example.com", "StrongPass!234")
        self.staff = APIClient()
        self.staff.force_authenticate(self.staff_user)
        self.farmer_client = APIClient()
        self.farmer_client.force_authenticate(self.farmer)

    def scheme(self, **overrides):
        data = {
            "name": "State Millet Promotion Scheme",
            "short_code": "SMPS",
            "ministry": "State Department of Agriculture",
            "category": "subsidy",
            "description": f"Support for millet growers in the state. {DESCRIPTION_DISCLAIMER}",
            "eligibility": "Registered farmers of the district.",
            "benefits": "Input cost assistance per hectare.",
            "required_documents": "Aadhaar, land record, bank passbook.",
            "application_steps": "Apply at the block office before the season cut-off.",
            "official_url": "https://www.myscheme.gov.in/",
            "source_verified_on": timezone.localdate().isoformat(),
            "state_scope": "Gujarat,Maharashtra",
        }
        data.update(overrides)
        return data


class PublicReadTests(BaseSchemeTest):
    def test_anon_can_list_schemes(self):
        Scheme.objects.create(
            name="Sample Scheme", category="credit",
            description=f"Short term credit support. {DESCRIPTION_DISCLAIMER}",
            official_url="https://www.myscheme.gov.in/schemes/kcc",
            source_verified_on=timezone.localdate(),
        )
        res = self.anon.get("/api/v1/schemes/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["name"], "Sample Scheme")

    def test_anon_can_retrieve_single_scheme(self):
        scheme = Scheme.objects.create(
            name="PM Example", category="other",
            description=f"Example. {DESCRIPTION_DISCLAIMER}",
            official_url="https://pmkisan.gov.in/",
            source_verified_on=timezone.localdate(),
        )
        res = self.anon.get(f"/api/v1/schemes/{scheme.id}/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["official_url"], "https://pmkisan.gov.in/")
        self.assertTrue(res.data["is_active"])

    def test_disclaimer_constant_present_in_payload(self):
        scheme = Scheme.objects.create(
            name="PM Kisan", category="income_support",
            description=f"Income support. {DESCRIPTION_DISCLAIMER}",
            official_url="https://pmkisan.gov.in/",
            source_verified_on=timezone.localdate(),
        )
        res = self.anon.get(f"/api/v1/schemes/{scheme.id}/")
        self.assertEqual(res.data["disclaimer"], DISCLAIMER)
        self.assertEqual(
            res.data["disclaimer"],
            "Eligibility must be confirmed through the official authority.",
        )

    def test_inactive_scheme_hidden_from_public(self):
        scheme = Scheme.objects.create(
            name="Closed Scheme", category="other",
            description=f"Old scheme. {DESCRIPTION_DISCLAIMER}",
            official_url="https://www.myscheme.gov.in/",
            source_verified_on=timezone.localdate(),
            is_active=False,
        )
        self.assertEqual(self.anon.get("/api/v1/schemes/").data["count"], 0)
        self.assertEqual(self.anon.get(f"/api/v1/schemes/{scheme.id}/").status_code, 404)
        staff_list = self.staff.get("/api/v1/schemes/?include_inactive=1")
        self.assertEqual(staff_list.data["count"], 1)
        self.assertEqual(self.staff.get(f"/api/v1/schemes/{scheme.id}/").status_code, 200)


class WritePermissionTests(BaseSchemeTest):
    def test_anonymous_write_rejected(self):
        res = self.anon.post("/api/v1/schemes/", self.scheme(), format="json")
        self.assertIn(res.status_code, (401, 403))
        self.assertFalse(Scheme.objects.exists())

    def test_non_staff_authenticated_write_rejected(self):
        res = self.farmer_client.post("/api/v1/schemes/", self.scheme(), format="json")
        self.assertEqual(res.status_code, 403)
        self.assertFalse(Scheme.objects.exists())

    def test_staff_can_create_scheme(self):
        res = self.staff.post("/api/v1/schemes/", self.scheme(), format="json")
        self.assertEqual(res.status_code, 201, res.data)
        scheme = Scheme.objects.get()
        self.assertEqual(scheme.state_scope, "Gujarat,Maharashtra")
        self.assertFalse(scheme.is_all_india)

    def test_staff_create_requires_official_authority_note_in_description(self):
        bad = self.scheme(description="Support without any caution note.")
        res = self.staff.post("/api/v1/schemes/", bad, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.data["success"])
        self.assertIn("description", res.data["error"]["errors"])


class FilterTests(BaseSchemeTest):
    def setUp(self):
        super().setUp()
        today = timezone.localdate()
        self.credit = Scheme.objects.create(
            name="Kisan Credit Card", category="credit",
            description=f"Short term crop loans through banks. {DESCRIPTION_DISCLAIMER}",
            official_url="https://www.myscheme.gov.in/schemes/kcc", source_verified_on=today,
        )
        self.insurance = Scheme.objects.create(
            name="PMFBY", category="insurance",
            description=f"Crop insurance with low farmer premium. {DESCRIPTION_DISCLAIMER}",
            official_url="https://pmfby.gov.in/", source_verified_on=today,
            state_scope="Punjab,Haryana",
        )
        self.soil = Scheme.objects.create(
            name="Soil Health Card", category="soil",
            description=f"Free soil testing and advisory. {DESCRIPTION_DISCLAIMER}",
            official_url="https://www.soilhealth.dac.gov.in/", source_verified_on=today,
        )

    def test_category_filter(self):
        res = self.anon.get("/api/v1/schemes/?category=credit")
        self.assertEqual([s["id"] for s in res.data["results"]], [self.credit.id])

    def test_search_matches_name_and_description(self):
        by_name = self.anon.get("/api/v1/schemes/?search=PMFBY")
        self.assertEqual(by_name.data["count"], 1)
        by_text = self.anon.get("/api/v1/schemes/?search=soil testing")
        self.assertEqual([s["id"] for s in by_text.data["results"]], [self.soil.id])

    def test_state_filter_includes_all_india_and_scoped(self):
        res = self.anon.get("/api/v1/schemes/?state=Punjab")
        names = sorted(s["name"] for s in res.data["results"])
        self.assertEqual(names, ["Kisan Credit Card", "PMFBY", "Soil Health Card"])
        res = self.anon.get("/api/v1/schemes/?state=Kerala")
        self.assertEqual(
            sorted(s["name"] for s in res.data["results"]),
            ["Kisan Credit Card", "Soil Health Card"],
        )

    def test_default_ordering_is_name(self):
        res = self.anon.get("/api/v1/schemes/")
        self.assertEqual(
            [s["name"] for s in res.data["results"]],
            ["Kisan Credit Card", "PMFBY", "Soil Health Card"],
        )
        res = self.anon.get("/api/v1/schemes/?ordering=-name")
        self.assertEqual(res.data["results"][0]["name"], "Soil Health Card")


class SeedCommandTests(BaseSchemeTest):
    def test_seed_creates_only_widely_known_schemes(self):
        call_command("seed_schemes")
        schemes = list(Scheme.objects.order_by("name"))
        self.assertGreaterEqual(len(schemes), 8)
        names = " | ".join(s.name for s in schemes)
        for expected in ["PM-KISAN", "Kisan Credit Card", "PMFBY", "Soil Health Card", "PMFME"]:
            self.assertIn(expected, names)
        for scheme in schemes:
            self.assertTrue(scheme.official_url.startswith("https://"), scheme.name)
            self.assertTrue(scheme.source_verified_on <= timezone.localdate())
            self.assertTrue(scheme.description.endswith(DESCRIPTION_DISCLAIMER), scheme.name)

    def test_seed_is_idempotent(self):
        call_command("seed_schemes")
        first = Scheme.objects.count()
        call_command("seed_schemes")
        self.assertEqual(Scheme.objects.count(), first)
