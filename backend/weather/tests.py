import json
import urllib.error
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from farms.models import Farm
from notifications.models import Notification
from weather.models import WeatherAlert, WeatherRecord
from weather.services import evaluate_alerts_for_record, weather_text_for_code

OPEN_METEO_PAYLOAD = {
    "current": {
        "temperature_2m": 28.5,
        "relative_humidity_2m": 60,
        "precipitation": 0.0,
        "weather_code": 2,
        "wind_speed_10m": 12.0,
    },
    "daily": {
        "time": ["2026-10-21", "2026-10-22"],
        "temperature_2m_max": [33.0, 41.0],
        "temperature_2m_min": [20.0, 22.0],
        "precipitation_sum": [0.0, 35.0],
        "weather_code": [2, 65],
    },
}


class FakeHTTPResponse:
    def __init__(self, payload):
        self._payload = payload

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def make_farm(owner, name="Riverfield", with_coords=True):
    kwargs = {
        "owner": owner, "name": name, "location": "Anand, Gujarat", "area": Decimal("3.0"),
        "soil_type": "loamy", "irrigation_method": "borewell",
    }
    if with_coords:
        kwargs.update({"latitude": Decimal("22.3"), "longitude": Decimal("71.5")})
    return Farm.objects.create(**kwargs)


class WeatherApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.farm = make_farm(self.user)

    def test_unauthenticated_cannot_access(self):
        anon = APIClient()
        self.assertEqual(anon.get(f"/api/v1/weather/current/?farm={self.farm.id}").status_code, 401)
        self.assertEqual(anon.get("/api/v1/weather/alerts/").status_code, 401)

    def test_current_rejects_other_farmers_farm(self):
        other_farm = make_farm(self.other, name="Other field")
        with patch("weather.services.urllib.request.urlopen",
                   return_value=FakeHTTPResponse(OPEN_METEO_PAYLOAD)) as mocked:
            res = self.client.get(f"/api/v1/weather/current/?farm={other_farm.id}")
        self.assertEqual(res.status_code, 404)
        mocked.assert_not_called()

    def test_missing_coordinates_returns_honest_message(self):
        farm = make_farm(self.user, name="No coords", with_coords=False)
        res = self.client.get(f"/api/v1/weather/current/?farm={farm.id}")
        self.assertEqual(res.status_code, 400)
        self.assertIn("latitude/longitude", res.data["error"]["message"])

    def test_current_fetches_provider_once_then_uses_cache(self):
        url = f"/api/v1/weather/current/?farm={self.farm.id}"
        with patch("weather.services.urllib.request.urlopen",
                   return_value=FakeHTTPResponse(OPEN_METEO_PAYLOAD)) as mocked:
            first = self.client.get(url)
            second = self.client.get(url)
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(second.status_code, 200, second.data)
        mocked.assert_called_once()
        self.assertEqual(WeatherRecord.objects.filter(farm=self.farm).count(), 1)
        self.assertTrue(first.data["from_cache"] is False)
        self.assertTrue(second.data["from_cache"] is True)
        self.assertEqual(first.data["current"]["weather_text"], "Partly cloudy")

    def test_provider_failure_returns_503_json_not_crash(self):
        with patch("weather.services.urllib.request.urlopen",
                   side_effect=urllib.error.URLError("dns fail")):
            res = self.client.get(f"/api/v1/weather/current/?farm={self.farm.id}")
        self.assertEqual(res.status_code, 503)
        self.assertFalse(res.data["success"])
        self.assertEqual(res.data["error"]["code"], "service_unavailable")
        self.assertEqual(WeatherRecord.objects.count(), 0)

    def test_forecast_includes_daily_and_source_disclaimer(self):
        with patch("weather.services.urllib.request.urlopen",
                   return_value=FakeHTTPResponse(OPEN_METEO_PAYLOAD)):
            res = self.client.get(f"/api/v1/weather/forecast/?farm={self.farm.id}")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(len(res.data["daily"]), 2)
        self.assertEqual(res.data["source"], "forecast-model (not an official emergency warning)")

    def test_forecast_fetch_autoevaluates_and_dedupes_alerts(self):
        record = WeatherRecord.objects.create(
            farm=self.farm, latitude=Decimal("22.3"), longitude=Decimal("71.5"),
            current={"wind_kmh": 12}, daily=[
                {"date": "2026-10-22", "temp_max_c": 41.0, "temp_min_c": 22.0, "precip_mm": 35.0},
            ],
            fetched_at=timezone.now(),
        )
        created_first = evaluate_alerts_for_record(record)
        created_second = evaluate_alerts_for_record(record)
        self.assertEqual(len(created_first), 2)  # heavy_rain + heat from crafted values
        self.assertEqual(created_second, [])
        self.assertEqual(WeatherAlert.objects.filter(farm=self.farm).count(), 2)
        self.assertTrue(all(a.source == "forecast-model (not an official emergency warning)"
                            for a in created_first))
        self.assertTrue(Notification.objects.filter(user=self.user).exists())


class WeatherAlertApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.farm = make_farm(self.user)
        self.alert = WeatherAlert.objects.create(
            farmer=self.user, farm=self.farm, alert_type="heavy_rain", severity="medium",
            message="Heavy rain expected tomorrow.", date_bucket=timezone.localdate(),
        )
        self.other_alert = WeatherAlert.objects.create(
            farmer=self.other, farm=make_farm(self.other, name="Sita field"),
            alert_type="heat", severity="medium", message="Heat.",
            date_bucket=timezone.localdate(),
        )

    def test_alerts_list_only_own_farms_alerts(self):
        res = self.client.get("/api/v1/weather/alerts/")
        self.assertEqual(res.status_code, 200)
        ids = [row["id"] for row in res.data["results"]]
        self.assertEqual(ids, [self.alert.id])
        self.assertNotIn(self.other_alert.id, ids)

    def test_patch_read_updates_state(self):
        res = self.client.patch(f"/api/v1/weather/alerts/{self.alert.id}/read/")
        self.assertEqual(res.status_code, 200, res.data)
        self.alert.refresh_from_db()
        self.assertTrue(self.alert.is_read)
        self.assertTrue(res.data["source"].startswith("forecast-model"))

    def test_read_rejects_other_farmers_alert(self):
        res = self.client.patch(f"/api/v1/weather/alerts/{self.other_alert.id}/read/")
        self.assertEqual(res.status_code, 404)
        self.other_alert.refresh_from_db()
        self.assertFalse(self.other_alert.is_read)

    def test_get_method_on_read_endpoint_not_allowed(self):
        res = self.client.get(f"/api/v1/weather/alerts/{self.alert.id}/read/")
        self.assertEqual(res.status_code, 405)


class WeatherCommandTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.farm = make_farm(self.user)
        self.record = WeatherRecord.objects.create(
            farm=self.farm, latitude=Decimal("22.3"), longitude=Decimal("71.5"),
            current={"temp_c": 15, "wind_kmh": 45},
            daily=[{"date": "2026-10-22", "temp_max_c": 30, "temp_min_c": 3.0, "precip_mm": 5}],
            fetched_at=timezone.now(),
        )

    def test_generate_command_creates_frost_and_wind_alerts(self):
        call_command("generate_weather_alerts", verbosity=0)
        types = set(WeatherAlert.objects.values_list("alert_type", flat=True))
        self.assertEqual(types, {"frost", "wind"})
        self.record.refresh_from_db()
        self.assertIsNotNone(self.record.alerts_evaluated_at)

    def test_wmo_code_mapping(self):
        self.assertEqual(weather_text_for_code(95), "Thunderstorm")
        self.assertEqual(weather_text_for_code(0), "Clear sky")
        self.assertIn("Unknown", weather_text_for_code(12345))
