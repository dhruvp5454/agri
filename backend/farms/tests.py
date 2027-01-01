from rest_framework import status
from rest_framework.test import APIClient
from django.contrib.auth.models import User
from django.test import TestCase

from farms.models import Farm


class FarmApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.payload = {
            "name": "Riverfield", "location": "Anand, Gujarat", "area": "4.5",
            "area_unit": "acre", "soil_type": "loamy", "irrigation_method": "borewell",
        }

    def test_create_farm(self):
        res = self.client.post("/api/v1/farms/", self.payload, format="json")
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        self.assertEqual(Farm.objects.filter(owner=self.user).count(), 1)

    def test_rejects_non_positive_area(self):
        res = self.client.post("/api/v1/farms/", {**self.payload, "area": "-2"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.data["success"])

    def test_rejects_duplicate_name_same_owner(self):
        self.client.post("/api/v1/farms/", self.payload, format="json")
        res = self.client.post("/api/v1/farms/", self.payload, format="json")
        self.assertEqual(res.status_code, 400)

    def test_unauthenticated_cannot_list(self):
        anon = APIClient()
        self.assertEqual(anon.get("/api/v1/farms/").status_code, 401)

    def test_ownership_isolation(self):
        farm = Farm.objects.create(owner=self.other, **{k: v for k, v in self.payload.items()
                            if k not in {"area_unit", "soil_type", "irrigation_method"}} | {"area": 2})
        res = self.client.get(f"/api/v1/farms/{farm.id}/")
        self.assertEqual(res.status_code, 404)
        res = self.client.delete(f"/api/v1/farms/{farm.id}/")
        self.assertEqual(res.status_code, 404)
        farm.refresh_from_db()
        self.assertEqual(farm.name, self.payload["name"])

    def test_update_and_delete(self):
        farm = Farm.objects.create(owner=self.user, **{**self.payload, "area": 3})
        res = self.client.patch(f"/api/v1/farms/{farm.id}/", {"name": "Renamed"}, format="json")
        self.assertEqual(res.status_code, 200)
        farm.refresh_from_db()
        self.assertEqual(farm.name, "Renamed")
        self.assertEqual(self.client.delete(f"/api/v1/farms/{farm.id}/").status_code, 204)
