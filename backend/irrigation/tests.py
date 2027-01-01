from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from crops.models import Crop
from farms.models import Farm
from irrigation.models import Device, IrrigationEvent, IrrigationSchedule, SensorReading
from weather.models import WeatherRecord


def make_farm(owner, name="Field A", **extra):
    defaults = {
        "location": "Anand", "area": Decimal("2.0"),
        "soil_type": "loamy", "irrigation_method": "borewell",
        "latitude": Decimal("22.3"), "longitude": Decimal("71.5"),
    }
    defaults.update(extra)
    return Farm.objects.create(owner=owner, name=name, **defaults)


class IrrigationScheduleApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.farm = make_farm(self.user)
        self.today = timezone.localdate()
        self.payload = {
            "farm": self.farm.id, "frequency_days": 5,
            "next_due_date": (self.today + timedelta(days=3)).isoformat(),
            "amount_note": "roughly one borewell run per session",
        }

    def test_unauthenticated_is_401(self):
        anon = APIClient()
        self.assertEqual(anon.get("/api/v1/irrigation/schedules/").status_code, 401)
        self.assertEqual(anon.get("/api/v1/irrigation/recommendations/").status_code, 401)

    def test_create_inherits_farm_method_but_editable(self):
        res = self.client.post("/api/v1/irrigation/schedules/", self.payload, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["method"], "borewell")
        res2 = self.client.post("/api/v1/irrigation/schedules/",
                                {**self.payload, "method": "drip"}, format="json")
        self.assertEqual(res2.status_code, 201, res2.data)
        self.assertEqual(res2.data["method"], "drip")

    def test_frequency_days_range_validation(self):
        for bad in (0, 61, 300):
            res = self.client.post("/api/v1/irrigation/schedules/",
                                   {**self.payload, "frequency_days": bad}, format="json")
            self.assertEqual(res.status_code, 400, bad)
        self.assertEqual(IrrigationSchedule.objects.count(), 0)

    def test_ownership_isolation(self):
        other_farm = make_farm(self.other, name="Sita field")
        schedule = IrrigationSchedule.objects.create(
            farmer=self.other, farm=other_farm, method="borewell", frequency_days=4,
            next_due_date=self.today)
        self.assertEqual(self.client.get(f"/api/v1/irrigation/schedules/{schedule.id}/").status_code, 404)
        self.assertEqual(self.client.post(f"/api/v1/irrigation/schedules/{schedule.id}/complete/",
                                          {}, format="json").status_code, 404)
        listing = self.client.get("/api/v1/irrigation/schedules/")
        self.assertEqual(listing.data["count"], 0)

    def test_complete_creates_event_and_advances_due_date(self):
        res = self.client.post("/api/v1/irrigation/schedules/", self.payload, format="json")
        schedule_id = res.data["id"]
        res = self.client.post(f"/api/v1/irrigation/schedules/{schedule_id}/complete/",
                               {"water_amount": "1200", "notes": "morning run"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        schedule = IrrigationSchedule.objects.get(pk=schedule_id)
        self.assertEqual(schedule.next_due_date,
                         self.today + timedelta(days=3 + 5))  # old due + frequency
        event = IrrigationEvent.objects.get(schedule=schedule)
        self.assertEqual(event.done_date, self.today)
        self.assertEqual(Decimal(str(event.water_amount)), Decimal("1200"))

    def test_complete_rejects_negative_water_amount(self):
        res = self.client.post("/api/v1/irrigation/schedules/", self.payload, format="json")
        res = self.client.post(f"/api/v1/irrigation/schedules/{res.data['id']}/complete/",
                               {"water_amount": "-5"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_crop_must_belong_to_schedule_farm(self):
        other_crop = Crop.objects.create(farm=make_farm(self.user, name="Field B"),
                                         crop_name="Cotton", planted_date=self.today)
        res = self.client.post("/api/v1/irrigation/schedules/",
                               {**self.payload, "crop": other_crop.id}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("crop", res.data["error"]["errors"])

    def test_past_next_due_date_rejected(self):
        res = self.client.post("/api/v1/irrigation/schedules/",
                               {**self.payload, "next_due_date": (self.today - timedelta(days=1)).isoformat()},
                               format="json")
        self.assertEqual(res.status_code, 400)


class IrrigationRecommendationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.today = timezone.localdate()
        self.clay = make_farm(self.user, name="Clay field", soil_type="clay")
        self.sandy = make_farm(self.user, name="Sandy field", soil_type="sandy")

    def _schedule(self, farm, freq=6, crop=None):
        return IrrigationSchedule.objects.create(
            farmer=self.user, farm=farm, crop=crop, method="borewell", frequency_days=freq,
            next_due_date=self.today + timedelta(days=2), active=True)

    def test_soil_type_shifts_frequency(self):
        self._schedule(self.clay)
        self._schedule(self.sandy)
        res = self.client.get("/api/v1/irrigation/recommendations/")
        self.assertEqual(res.status_code, 200)
        by_farm = {row["farm_name"]: row for row in res.data["recommendations"]}
        self.assertEqual(by_farm["Clay field"]["frequency_days"], 8)   # holds water -> less often
        self.assertEqual(by_farm["Sandy field"]["frequency_days"], 5)  # drains -> more often
        self.assertIn("holds moisture", by_farm["Clay field"]["assumptions"])

    def test_fresh_rainy_forecast_triggers_skip_guidance(self):
        schedule = self._schedule(self.clay)
        WeatherRecord.objects.create(
            farm=self.clay, latitude=Decimal("22.3"), longitude=Decimal("71.5"),
            current={"wind_kmh": 8},
            daily=[{"date": (self.today + timedelta(days=1)).isoformat(), "precip_mm": 28}],
            fetched_at=timezone.now(),
        )
        res = self.client.get(f"/api/v1/irrigation/recommendations/?farm=" + str(self.clay.id))
        row = res.data["recommendations"][0]
        self.assertTrue(row["skip_next_irrigation"])
        self.assertIn("skipping", row["suggestion"].lower())
        self.assertEqual(row["schedule"], schedule.id)

    def test_stale_weather_record_is_ignored(self):
        self._schedule(self.clay)
        WeatherRecord.objects.create(
            farm=self.clay, latitude=Decimal("22.3"), longitude=Decimal("71.5"),
            current={"wind_kmh": 8},
            daily=[{"date": self.today.isoformat(), "precip_mm": 40}],
            fetched_at=timezone.now() - timedelta(hours=60),
        )
        res = self.client.get("/api/v1/irrigation/recommendations/")
        row = res.data["recommendations"][0]
        self.assertFalse(row["skip_next_irrigation"])
        self.assertIn("no cached forecast", row["assumptions"])

    def test_no_litres_claimed_when_amount_note_missing(self):
        self._schedule(self.clay)
        IrrigationSchedule.objects.filter(farmer=self.user).update(amount_note="")
        res = self.client.get("/api/v1/irrigation/recommendations/")
        row = res.data["recommendations"][0]
        self.assertIn("no litres are claimed", row["assumptions"])

    def test_farm_filter_and_ownership(self):
        self._schedule(self.clay)
        res = self.client.get(f"/api/v1/irrigation/recommendations/?farm={self.sandy.id}")
        self.assertEqual(res.data["count"], 0)
        foreign = make_farm(self.other, name="Foreign")
        res = self.client.get(f"/api/v1/irrigation/recommendations/?farm={foreign.id}")
        self.assertEqual(res.status_code, 404)

    def test_crop_stage_reported(self):
        crop = Crop.objects.create(farm=self.clay, crop_name="Wheat",
                                   planted_date=self.today - timedelta(days=120))
        self._schedule(self.clay, crop=crop)
        res = self.client.get("/api/v1/irrigation/recommendations/")
        row = res.data["recommendations"][0]
        self.assertIn("reproductive/late", row["assumptions"])
        self.assertEqual(row["crop"], crop.id)


class DeviceTelemetryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.anon = APIClient()
        self.farm = make_farm(self.user)
        self.foreign_farm = make_farm(self.other, name="Sita field")

    def _device(self, device_id="AGR-001", mode=Device.Mode.REAL, active=True,
                farmer=None, farm=None):
        device = Device.objects.create(
            farmer=farmer or self.user, farm=farm or self.farm,
            name=f"Node {device_id}", device_id=device_id, key_hash="",
            mode=mode, active=active,
        )
        key = device.set_key()
        return device, key

    def _telemetry(self, device, key, **extra):
        payload = {
            "device_id": device.device_id,
            "soil_moisture": "31.50",
            "temperature": "28.00",
            "humidity": "64.00",
            "pump_status": "off",
            **extra,
        }
        return self.anon.post("/api/v1/irrigation/telemetry/", payload, format="json",
                              HTTP_X_DEVICE_KEY=key)

    def test_create_returns_key_once_and_stores_hash(self):
        res = self.client.post("/api/v1/irrigation/devices/", {
            "farm": self.farm.id, "name": "North node", "device_id": "agr-001",
            "mode": "real",
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data["api_key"].startswith("agr_"))
        self.assertIn("api_key_notice", res.data)
        device = Device.objects.get(device_id="AGR-001")
        self.assertNotEqual(device.key_hash, res.data["api_key"])
        self.assertTrue(device.check_key(res.data["api_key"]))

        listing = self.client.get("/api/v1/irrigation/devices/")
        row = listing.data["results"][0]
        self.assertNotIn("api_key", row)
        self.assertNotIn("key_hash", row)

    def test_device_id_is_unique(self):
        self._device()
        res = self.client.post("/api/v1/irrigation/devices/", {
            "farm": self.farm.id, "name": "Duplicate", "device_id": "agr-001",
        }, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("device_id", res.data["error"]["errors"])

    def test_foreign_farm_cannot_own_a_device(self):
        res = self.client.post("/api/v1/irrigation/devices/", {
            "farm": self.foreign_farm.id, "name": "Trespass", "device_id": "AGR-002",
        }, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("farm", res.data["error"]["errors"])

    def test_device_scoping_by_owner(self):
        foreign, _ = self._device(device_id="AGR-999", farmer=self.other,
                                  farm=self.foreign_farm)
        mine, _ = self._device()
        self.assertEqual(self.client.get(
            f"/api/v1/irrigation/devices/{foreign.id}/").status_code, 404)
        self.assertEqual(self.client.get(
            f"/api/v1/irrigation/devices/{foreign.id}/readings/").status_code, 404)
        self.assertEqual(self.client.post(
            f"/api/v1/irrigation/devices/{foreign.id}/rotate-key/").status_code, 404)
        listing = self.client.get("/api/v1/irrigation/devices/")
        self.assertEqual([row["id"] for row in listing.data["results"]], [mine.id])

    def test_rotating_key_invalidates_the_old_one(self):
        device, key = self._device()
        res = self.client.post(f"/api/v1/irrigation/devices/{device.id}/rotate-key/")
        self.assertEqual(res.status_code, 200, res.data)
        new_key = res.data["api_key"]
        self.assertNotEqual(new_key, key)

        old_attempt = self._telemetry(device, key)
        self.assertEqual(old_attempt.status_code, 401, old_attempt.data)
        self.assertEqual(old_attempt.data["error"]["code"], "invalid_device_credentials")

        fresh = self._telemetry(device, new_key)
        self.assertEqual(fresh.status_code, 201, fresh.data)
        device.refresh_from_db()
        self.assertIsNotNone(device.last_seen_at)
        self.assertEqual(device.readings.count(), 1)

    def test_telemetry_rejects_bad_credentials_and_inactive_devices(self):
        device, key = self._device()
        missing = self.anon.post("/api/v1/irrigation/telemetry/", {
            "device_id": device.device_id, "soil_moisture": "20"}, format="json")
        self.assertEqual(missing.status_code, 401, missing.data)

        wrong = self._telemetry(device, "agr_not-the-key")
        self.assertEqual(wrong.status_code, 401, wrong.data)
        self.assertEqual(wrong.data["error"]["code"], "invalid_device_credentials")

        unknown = self._telemetry(Device(device_id="AGR-404", key_hash=""), key)
        self.assertEqual(unknown.status_code, 401, unknown.data)

        device.active = False
        device.save(update_fields=["active", "updated_at"])
        inactive = self._telemetry(device, key)
        self.assertEqual(inactive.status_code, 401, inactive.data)
        self.assertEqual(SensorReading.objects.count(), 0)

    def test_telemetry_labels_simulated_devices(self):
        real, real_key = self._device(device_id="AGR-001")
        simulated, sim_key = self._device(device_id="AGR-002", mode=Device.Mode.SIMULATED)
        self.assertEqual(self._telemetry(real, real_key).status_code, 201)
        self.assertEqual(self._telemetry(simulated, sim_key).status_code, 201)

        real_reading = SensorReading.objects.get(device=real)
        sim_reading = SensorReading.objects.get(device=simulated)
        self.assertEqual(real_reading.source, SensorReading.Source.DEVICE)
        self.assertEqual(sim_reading.source, SensorReading.Source.SIMULATED)

        listing = self.client.get("/api/v1/irrigation/readings/?source=simulated")
        self.assertEqual(listing.data["count"], 1)
        self.assertEqual(listing.data["results"][0]["source_label"], "Simulated device")

    def test_telemetry_requires_at_least_one_measurement(self):
        device, key = self._device()
        res = self.anon.post("/api/v1/irrigation/telemetry/", {
            "device_id": device.device_id, "pump_status": "on"}, format="json",
            HTTP_X_DEVICE_KEY=key)
        self.assertEqual(res.status_code, 400, res.data)

    def test_telemetry_rejects_a_future_timestamp(self):
        device, key = self._device()
        res = self._telemetry(device, key, recorded_at=(
            timezone.now() + timedelta(hours=2)).isoformat())
        self.assertEqual(res.status_code, 400, res.data)
        self.assertEqual(SensorReading.objects.count(), 0)

    def test_readings_are_scoped_to_the_owner(self):
        mine, mine_key = self._device()
        foreign, foreign_key = self._device(device_id="AGR-777", farmer=self.other,
                                            farm=self.foreign_farm)
        self.assertEqual(self._telemetry(mine, mine_key).status_code, 201)
        self.assertEqual(self._telemetry(foreign, foreign_key).status_code, 201)

        listing = self.client.get("/api/v1/irrigation/readings/")
        self.assertEqual(listing.data["count"], 1)
        self.assertEqual(listing.data["results"][0]["device"], mine.id)

        other_client = APIClient()
        other_client.force_authenticate(self.other)
        self.assertEqual(other_client.get("/api/v1/irrigation/readings/").data["count"], 1)

    def test_device_action_lists_recent_readings_with_mode(self):
        device, key = self._device(mode=Device.Mode.SIMULATED)
        self._telemetry(device, key)
        res = self.client.get(f"/api/v1/irrigation/devices/{device.id}/readings/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["mode"], "simulated")
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["device_id"], device.device_id)
