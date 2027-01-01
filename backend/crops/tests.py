from datetime import date, timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from crops.models import Crop
from farms.models import Farm


class CropApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.farm = Farm.objects.create(owner=self.user, name="F1", location="Anand", area=5)
        self.their_farm = Farm.objects.create(owner=self.other, name="F2", location="Surat", area=3)

    def test_create_crop(self):
        res = self.client.post("/api/v1/crops/", {
            "farm": self.farm.id, "crop_name": "Wheat", "variety": "GW-366",
            "season": "rabi", "planted_date": "2026-06-01",
            "expected_harvest_date": "2026-11-01", "status": "active",
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(Crop.objects.filter(farm=self.farm).count(), 1)

    def test_cannot_add_crop_to_other_farmers_farm(self):
        res = self.client.post("/api/v1/crops/", {
            "farm": self.their_farm.id, "crop_name": "Cotton",
        }, format="json")
        self.assertEqual(res.status_code, 400)

    def test_harvest_before_planting_rejected(self):
        res = self.client.post("/api/v1/crops/", {
            "farm": self.farm.id, "crop_name": "Onion",
            "planted_date": "2026-06-10", "expected_harvest_date": "2026-06-01",
        }, format="json")
        self.assertEqual(res.status_code, 400)

    def test_list_scoped_to_owner(self):
        Crop.objects.create(farm=self.their_farm, crop_name="Hidden")
        Crop.objects.create(farm=self.farm, crop_name="Mine")
        res = self.client.get("/api/v1/crops/")
        self.assertEqual(res.status_code, 200)
        names = [c["crop_name"] for c in res.data["results"]]
        self.assertEqual(names, ["Mine"])

    def test_upcoming_harvests_and_summary(self):
        today = date.today()
        Crop.objects.create(farm=self.farm, crop_name="Wheat", status="active",
                            expected_harvest_date=today + timedelta(days=10))
        Crop.objects.create(farm=self.farm, crop_name="Far", status="active",
                            expected_harvest_date=today + timedelta(days=200))
        Crop.objects.create(farm=self.farm, crop_name="Done", status="harvested")
        res = self.client.get("/api/v1/crops/upcoming_harvests/")
        self.assertEqual([c["crop_name"] for c in res.data["results"]], ["Wheat"])
        summary = self.client.get("/api/v1/crops/summary/").data
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["active"], 2)
        self.assertEqual(summary["harvested"], 1)
