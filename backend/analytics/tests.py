from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from analytics import services
from crops.models import Crop
from farm_finance.models import Transaction
from farms.models import Farm

SUMMARY = "/api/v1/analytics/summary/"
MONTHLY = "/api/v1/analytics/monthly/"
BY_FARM = "/api/v1/analytics/by-farm/"
BY_CROP = "/api/v1/analytics/by-crop/"
YEARLY = "/api/v1/analytics/yearly/"


class AnalyticsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.today = timezone.localdate()
        self.farm1 = Farm.objects.create(owner=self.user, name="FarmOne", location="X",
                                         area=Decimal("3"), area_unit="acre")
        self.farm2 = Farm.objects.create(owner=self.user, name="FarmTwo", location="Y",
                                         area=Decimal("2"), area_unit="acre")
        self.crop1 = Crop.objects.create(farm=self.farm1, crop_name="Wheat", variety="HD-29",
                                         season="rabi", area=Decimal("1"), area_unit="acre")

    def tx(self, type_, category, amount, *, days_ago=0, farm=None, crop=None, user=None,
           date=None):
        return Transaction.objects.create(
            farmer=user or self.user, farm=farm, crop=crop, type=type_, category=category,
            amount=Decimal(amount), date=date or (self.today - timedelta(days=days_ago)))

    # ---- service-level: correct to the paisa ----
    def test_service_totals_correct_to_paisa(self):
        qs = services.ledger_queryset(Transaction, self.user)
        self.tx("income", "crop_sale", "12345.67")
        self.tx("expense", "seed", "1000.005")  # rounds to 1000.01? no, stored 2dp
        self.tx("expense", "labor", "2000.33")
        # force exact stored values
        Transaction.objects.filter(amount__startswith="1000").update(amount=Decimal("1000.00"))
        t = services.totals(qs)
        self.assertEqual(t["income"], Decimal("12345.67"))
        self.assertEqual(t["expense"], Decimal("3000.33"))
        self.assertEqual(t["net"], Decimal("9345.34"))

    def test_service_empty_returns_zeros(self):
        qs = services.ledger_queryset(Transaction, self.user)
        t = services.totals(qs)
        self.assertEqual(t["income"], Decimal("0.00"))
        self.assertEqual(t["expense"], Decimal("0.00"))
        self.assertEqual(t["net"], Decimal("0.00"))
        s = services.summary(qs)
        self.assertEqual(s["transaction_count"], 0)
        self.assertEqual(s["by_category"], [])

    def test_service_negative_net_is_loss(self):
        qs = services.ledger_queryset(Transaction, self.user)
        self.tx("expense", "seed", "5000.00")
        self.tx("expense", "labor", "2000.00")
        self.tx("income", "crop_sale", "1000.00")
        t = services.totals(qs)
        self.assertEqual(t["net"], Decimal("-6000.00"))

    def test_service_monthly_fills_missing_months_with_zeros(self):
        qs = services.ledger_queryset(Transaction, self.user)
        self.tx("income", "crop_sale", "500.00", days_ago=0)
        out = services.monthly_series(qs, months=12)
        self.assertEqual(len(out["series"]), 12)
        this_month = out["series"][-1]
        self.assertEqual(this_month["month"], f"{self.today.year:04d}-{self.today.month:02d}")
        self.assertEqual(this_month["income"], Decimal("500.00"))
        # earlier months that had no data are zeros
        self.assertEqual(out["series"][0]["net"], Decimal("0.00"))

    def test_service_by_crop_unassigned_bucket(self):
        qs = services.ledger_queryset(Transaction, self.user)
        self.tx("expense", "seed", "300.00", crop=self.crop1)
        self.tx("expense", "other", "200.00", crop=None)  # unassigned
        rows = {r["label"]: r for r in services.by_crop(qs)}
        self.assertIn("Unassigned", rows)
        self.assertEqual(rows["Unassigned"]["expense"], Decimal("200.00"))
        self.assertIn("Wheat (HD-29) @ FarmOne", rows)

    # ---- API-level ----
    def test_summary_endpoint_income_expense_net(self):
        self.tx("income", "crop_sale", "8000.50", farm=self.farm1, crop=self.crop1)
        self.tx("expense", "fertilizer", "2000.25", farm=self.farm1)
        res = self.client.get(SUMMARY)
        self.assertEqual(res.status_code, 200)
        body = res.json()  # JSON wire: Decimals are serialized as strings per API contract
        self.assertEqual(body["income_total"], "8000.50")
        self.assertEqual(body["expense_total"], "2000.25")
        self.assertEqual(body["net_profit"], "6000.25")
        self.assertEqual(body["transaction_count"], 2)
        cats = {c["category"]: c["total"] for c in body["by_category"]}
        self.assertEqual(cats["crop_sale"], "8000.50")
        self.assertEqual(cats["fertilizer"], "2000.25")

    def test_summary_date_filter_inclusive_both_ends(self):
        a = self.today - timedelta(days=30)
        b = self.today - timedelta(days=10)
        self.tx("expense", "other", "111.11", date=a)
        self.tx("expense", "other", "222.22", date=b)
        self.tx("expense", "other", "999.99", date=self.today - timedelta(days=45))  # outside
        res = self.client.get(SUMMARY, {"date_from": a.isoformat(), "date_to": b.isoformat()})
        self.assertEqual(res.json()["transaction_count"], 2)
        self.assertEqual(res.json()["expense_total"], "333.33")

    def test_summary_farm_filter(self):
        self.tx("expense", "seed", "1000.00", farm=self.farm1)
        self.tx("expense", "seed", "2500.00", farm=self.farm2)
        res = self.client.get(SUMMARY, {"farm": self.farm2.id})
        self.assertEqual(res.json()["expense_total"], "2500.00")
        self.assertEqual(res.json()["transaction_count"], 1)

    def test_empty_period_returns_zeros_not_crash(self):
        res = self.client.get(SUMMARY)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["income_total"], "0.00")
        self.assertEqual(body["net_profit"], "0.00")
        self.assertEqual(body["by_category"], [])
        self.assertEqual(self.client.get(BY_FARM).status_code, 200)
        self.assertEqual(self.client.get(BY_CROP).json()["by_crop"], [])
        self.assertEqual(self.client.get(YEARLY).json()["series"], [])

    def test_by_farm_and_yearly_endpoints(self):
        self.tx("income", "crop_sale", "4000.00", farm=self.farm1,
                date=self.today - timedelta(days=200))
        self.tx("expense", "labor", "1500.00", farm=self.farm2, date=self.today)
        bf = self.client.get(BY_FARM).json()["by_farm"]
        labels = {r["label"]: r for r in bf}
        self.assertEqual(labels["FarmOne"]["net"], "4000.00")
        self.assertEqual(labels["FarmTwo"]["net"], "-1500.00")
        yr = self.client.get(YEARLY).json()["series"]
        self.assertEqual(sum(Decimal(r["income"]) for r in yr), Decimal("4000.00"))

    def test_scoping_excludes_other_users_rows(self):
        self.tx("income", "crop_sale", "5000.00")
        self.tx("income", "crop_sale", "99999.00", user=self.other)
        res = self.client.get(SUMMARY)
        self.assertEqual(res.json()["income_total"], "5000.00")
        self.assertEqual(res.json()["transaction_count"], 1)

    def test_unauthenticated_analytics_401(self):
        anon = APIClient()
        for url in (SUMMARY, MONTHLY, BY_FARM, BY_CROP, YEARLY):
            self.assertEqual(anon.get(url).status_code, 401, url)
