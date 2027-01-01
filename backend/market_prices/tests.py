from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from market_prices.models import MarketPrice


def make_price(crop="Onion", market="Indore", state="Madhya Pradesh",
               obs_date=None, modal="1500.00", source=MarketPrice.SOURCE_SAMPLE_SEED,
               unit=MarketPrice.Unit.QUINTAL):
    return MarketPrice.objects.create(
        crop_name=crop, market=market, state=state, district="Indore",
        min_price=Decimal("1200.00"), max_price=Decimal("1900.00"),
        modal_price=Decimal(modal), unit=unit,
        obs_date=obs_date or timezone.localdate(),
        source=source,
    )


class MarketPriceApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("priceuser", "p@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        today = timezone.localdate()
        make_price("Onion", "Indore", "Madhya Pradesh", today - timedelta(days=5), "1500.00")
        make_price("Onion", "Indore", "Madhya Pradesh", today, "1700.00")
        make_price("Onion", "Latur", "Maharashtra", today - timedelta(days=1), "1300.00")
        make_price("Wheat", "Karnal", "Haryana", today, "2450.00")

    def test_list_requires_auth(self):
        anon = APIClient()
        res = anon.get("/api/v1/market-prices/")
        self.assertEqual(res.status_code, 401)

    def test_list_returns_all_for_authenticated_user(self):
        res = self.client.get("/api/v1/market-prices/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["count"], 4)
        row = res.data["results"][0]
        self.assertIn("is_sample_data", row)
        self.assertIn("last_updated", row)

    def test_filter_by_crop_market_state(self):
        res = self.client.get("/api/v1/market-prices/", {"crop": "Wheat"})
        self.assertEqual(res.data["count"], 1)
        res = self.client.get("/api/v1/market-prices/", {"market": "latur"})
        self.assertEqual([r["market"] for r in res.data["results"]], ["Latur"])
        res = self.client.get("/api/v1/market-prices/", {"state": "Maharashtra"})
        self.assertEqual(res.data["count"], 1)

    def test_filter_by_date_range(self):
        today = timezone.localdate()
        start = (today - timedelta(days=2)).isoformat()
        end = today.isoformat()
        res = self.client.get("/api/v1/market-prices/",
                              {"crop": "Onion", "obs_date_from": start, "obs_date_to": end})
        self.assertEqual(res.data["count"], 2)  # Indore-today + Latur(yesterday)
        res = self.client.get("/api/v1/market-prices/", {"obs_date_from": end})
        self.assertEqual(res.data["count"], 2)

    def test_ordering_by_modal_price(self):
        res = self.client.get("/api/v1/market-prices/", {"ordering": "modal_price"})
        prices = [Decimal(r["modal_price"]) for r in res.data["results"]]
        self.assertEqual(prices, sorted(prices))
        res = self.client.get("/api/v1/market-prices/", {"ordering": "-obs_date"})
        dates = [r["obs_date"] for r in res.data["results"]]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_duplicate_crop_market_unit_date_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                make_price("Onion", "Indore", "Madhya Pradesh", timezone.localdate())

    def test_latest_returns_max_date_per_crop_market(self):
        res = self.client.get("/api/v1/market-prices/latest/")
        self.assertEqual(res.status_code, 200, res.data)
        rows = res.data["results"]
        pairs = {(r["crop_name"], r["market"]) for r in rows}
        self.assertEqual(pairs, {("Onion", "Indore"), ("Onion", "Latur"), ("Wheat", "Karnal")})
        indore = next(r for r in rows if r["market"] == "Indore")
        self.assertEqual(Decimal(indore["modal_price"]), Decimal("1700.00"))  # today's row wins

    def test_latest_flags_sample_data(self):
        make_price("Tomato", "Guntur", "Andhra Pradesh", timezone.localdate(),
                   "1600.00", source="agmarknet")
        res = self.client.get("/api/v1/market-prices/latest/")
        rows = res.data["results"]
        sample = next(r for r in rows if r["market"] == "Indore")
        live = next(r for r in rows if r["market"] == "Guntur")
        self.assertTrue(sample["is_sample_data"])
        self.assertFalse(live["is_sample_data"])


class LiveFetchTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("refresher", "r@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    @override_settings(MARKET_DATA_API_KEY="")
    def test_refresh_without_api_key_returns_503(self):
        res = self.client.post("/api/v1/market-prices/refresh/", {"crop": "Onion"}, format="json")
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.data["error"]["code"], "service_unavailable")

    @override_settings(MARKET_DATA_API_KEY="")
    def test_service_raises_service_unavailable(self):
        from core.exceptions import ServiceUnavailableError
        from market_prices.services import fetch_live_prices
        with self.assertRaises(ServiceUnavailableError):
            fetch_live_prices("Onion", "Madhya Pradesh")
