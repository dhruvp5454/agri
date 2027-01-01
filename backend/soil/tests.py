from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from farms.models import Farm
from soil.models import SoilTest
from soil.services import classify


def make_farm(owner, name="Field A"):
    return Farm.objects.create(owner=owner, name=name, location="Anand", area=Decimal("2.0"))


class SoilApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.farm = make_farm(self.user)
        self.today = timezone.localdate()
        self.payload = {
            "farm": self.farm.id,
            "test_date": self.today.isoformat(),
            "ph": "6.8", "nitrogen": "60", "phosphorus": "12",
            "potassium": "140", "organic_carbon": "0.6",
        }

    def test_unauthenticated_is_401(self):
        anon = APIClient()
        self.assertEqual(anon.get("/api/v1/soil-tests/").status_code, 401)
        self.assertEqual(anon.post("/api/v1/soil-tests/", self.payload, format="json").status_code, 401)

    def test_persistence_and_rating(self):
        res = self.client.post("/api/v1/soil-tests/", self.payload, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        detail = self.client.get(f"/api/v1/soil-tests/{res.data['id']}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(Decimal(str(detail.data["ph"])), Decimal("6.8"))
        self.assertEqual(detail.data["rating"]["ph"], "medium")
        self.assertEqual(detail.data["rating"]["nitrogen"], "medium")
        self.assertEqual(detail.data["rating"]["organic_carbon"], "medium")

    def test_validation_rejects_ph_15(self):
        res = self.client.post("/api/v1/soil-tests/", {**self.payload, "ph": "15"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.data["success"])
        self.assertIn("ph", res.data["error"]["errors"])
        self.assertEqual(SoilTest.objects.count(), 0)

    def test_validation_rejects_out_of_range_nutrients(self):
        res = self.client.post("/api/v1/soil-tests/", {**self.payload, "nitrogen": "600"}, format="json")
        self.assertEqual(res.status_code, 400)
        res = self.client.post("/api/v1/soil-tests/", {**self.payload, "organic_carbon": "25"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_farm_must_belong_to_farmer(self):
        foreign_farm = make_farm(self.other, name="Sita field")
        res = self.client.post("/api/v1/soil-tests/", {**self.payload, "farm": foreign_farm.id}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("farm", res.data["error"]["errors"])

    def test_ownership_isolation(self):
        record = SoilTest.objects.create(
            farmer=self.other, farm=make_farm(self.other, "Sita field2"),
            test_date=self.today, ph=Decimal("7.0"), nitrogen=Decimal("50"),
            phosphorus=Decimal("15"), potassium=Decimal("150"), organic_carbon=Decimal("0.6"))
        res = self.client.get(f"/api/v1/soil-tests/{record.id}/")
        self.assertEqual(res.status_code, 404)
        res = self.client.get(f"/api/v1/soil-tests/{record.id}/guidance/")
        self.assertEqual(res.status_code, 404)
        listing = self.client.get("/api/v1/soil-tests/")
        self.assertEqual(listing.data["count"], 0)

    def test_guidance_is_tied_to_values(self):
        res = self.client.post("/api/v1/soil-tests/", {
            **self.payload, "ph": "4.8", "ec": "5.2", "organic_carbon": "0.2",
            "nitrogen": "20", "zinc": "0.3",
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        guidance = self.client.get(f"/api/v1/soil-tests/{res.data['id']}/guidance/")
        self.assertEqual(guidance.status_code, 200)
        text = " ".join(guidance.data["guidance"]).lower()
        self.assertIn("lime", text)      # acidic pH
        self.assertIn("gypsum", text)    # sodic/high EC
        self.assertIn("compost", text)   # low organic carbon
        self.assertIn("zinc", text)
        self.assertEqual(
            guidance.data["disclaimer"],
            "For precise recommendations, get a laboratory soil test.")
        self.assertTrue(all(g.startswith("[general guidance") for g in guidance.data["guidance"]))

    def test_list_filters_farm_and_date_range(self):
        other_farm = make_farm(self.user, name="Field B")
        self.client.post("/api/v1/soil-tests/", self.payload, format="json")
        self.client.post("/api/v1/soil-tests/", {
            **self.payload, "farm": other_farm.id,
            "test_date": (self.today - timedelta(days=90)).isoformat(),
        }, format="json")
        res = self.client.get(f"/api/v1/soil-tests/?farm={self.farm.id}")
        self.assertEqual(res.data["count"], 1)
        res = self.client.get(f"/api/v1/soil-tests/?start_date={self.today.isoformat()}")
        self.assertEqual(res.data["count"], 1)
        res = self.client.get(
            f"/api/v1/soil-tests/?start_date={(self.today - timedelta(days=120)).isoformat()}"
            f"&end_date={(self.today - timedelta(days=30)).isoformat()}")
        self.assertEqual(res.data["count"], 1)

    def test_classification_edge_values(self):
        self.assertEqual(classify("ph", Decimal("5.5")), "medium")
        self.assertEqual(classify("ph", Decimal("5.49")), "low")
        self.assertEqual(classify("ph", Decimal("7.51")), "high")
        self.assertEqual(classify("potassium", Decimal("281")), "high")
        self.assertIsNone(classify("zinc", None))
