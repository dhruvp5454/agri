import csv
import io
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from crops.models import Crop
from farm_finance.models import Transaction
from farms.models import Farm
from reports.models import ReportRun

FARM_SUMMARY = "/api/v1/reports/farm-summary/"
FINANCIAL = "/api/v1/reports/financial/"
CROP_PERF = "/api/v1/reports/crop-performance/"
RUNS = "/api/v1/reports/"

FINANCIAL_COLUMNS = ["Date", "Type", "Category", "Farm", "Crop", "Description", "Amount"]


def data_rows(text, columns):
    """Yield the table data rows (as lists) that follow the matching header row."""
    reader = list(csv.reader(io.StringIO(text)))
    try:
        start = next(i for i, r in enumerate(reader) if r == columns)
    except StopIteration:
        return []
    out = []
    for r in reader[start + 1:]:
        if not r or r == ["Summary"]:
            break
        out.append(r)
    return out


class ReportsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.today = timezone.localdate()
        self.farm = Farm.objects.create(owner=self.user, name="Riverfield", location="Anand",
                                        village="Karsana", district="Anand", area=Decimal("4.5"),
                                        area_unit="acre", soil_type="loamy")
        self.crop = Crop.objects.create(farm=self.farm, crop_name="Wheat", variety="HD-29",
                                        season="rabi", area=Decimal("2"), area_unit="acre")

    def tx(self, type_, category, amount, *, days_ago=0, farm=None, crop=None, user=None):
        return Transaction.objects.create(
            farmer=user or self.user, farm=farm, crop=crop, type=type_, category=category,
            amount=Decimal(amount), date=self.today - timedelta(days=days_ago),
            description=f"{category} entry")

    # ---- auth ----
    def test_unauthenticated_reports_401(self):
        anon = APIClient()
        for url in (FARM_SUMMARY, FINANCIAL, CROP_PERF, RUNS):
            self.assertEqual(anon.get(url).status_code, 401, url)

    # ---- financial csv content matches ledger to the paisa ----
    def test_financial_csv_matches_ledger(self):
        self.tx("income", "crop_sale", "8000.50", crop=self.crop, farm=self.farm)
        self.tx("expense", "seed", "1500.25", farm=self.farm)
        self.tx("expense", "labor", "600.00", farm=self.farm)
        res = self.client.get(FINANCIAL, {"format": "csv"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "text/csv")
        text = res.content.decode("utf-8")
        rows = data_rows(text, FINANCIAL_COLUMNS)
        self.assertEqual(len(rows), 3)
        amounts = [Decimal(r[6]) for r in rows]
        self.assertEqual(sum(amounts), Decimal("5900.25"))  # 8000.50 - 1500.25 - 600.00
        self.assertIn("Income", text)

    def test_financial_csv_summary_block_present(self):
        self.tx("income", "crop_sale", "5000.00")
        text = self.client.get(FINANCIAL, {"format": "csv"}).content.decode("utf-8")
        reader = list(csv.reader(io.StringIO(text)))
        summary = {r[0]: r[1] for r in reader if len(r) == 2 and r[0] in (
            "Income total", "Expense total", "Net (income - expense)")}
        self.assertEqual(summary["Income total"], "5000.00")

    # ---- pdf ----
    def test_financial_pdf_starts_with_percent_pdf(self):
        self.tx("expense", "seed", "100.00")
        res = self.client.get(FINANCIAL, {"format": "pdf"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "application/pdf")
        self.assertTrue(res.content.startswith(b"%PDF"))
        self.assertGreater(len(res.content), 500)

    # ---- permission scoping ----
    def test_reports_never_expose_other_users_rows(self):
        self.tx("income", "crop_sale", "1111.11", farm=self.farm)
        self.tx("income", "crop_sale", "9999.99", user=self.other)
        text = self.client.get(FINANCIAL, {"format": "csv"}).content.decode("utf-8")
        self.assertIn("1111.11", text)
        self.assertNotIn("9999.99", text)
        rows = data_rows(text, FINANCIAL_COLUMNS)
        self.assertEqual(len(rows), 1)

    # ---- audit trail ----
    def test_report_run_audited(self):
        self.tx("expense", "seed", "250.00", farm=self.farm)
        self.client.get(FINANCIAL, {"format": "csv", "farm": self.farm.id})
        run = ReportRun.objects.get()
        self.assertEqual(run.farmer, self.user)
        self.assertEqual(run.report_type, "financial")
        self.assertEqual(run.format, "csv")
        self.assertEqual(run.row_count, 1)
        self.assertEqual(run.params["farm"], str(self.farm.id))

    def test_report_runs_list_scoped_and_paginated(self):
        self.client.get(FARM_SUMMARY, {"format": "csv"})
        self.client.get(FINANCIAL, {"format": "pdf"})
        ReportRun.objects.create(farmer=self.other, report_type="financial",
                                 params={}, format="csv", row_count=0)
        res = self.client.get(RUNS, {"page_size": "1"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 2)
        self.assertEqual(len(res.data["results"]), 1)
        types = {r["report_type"] for r in res.data["results"]}
        self.assertNotIn("crop_performance", types)

    # ---- header block ----
    def test_header_block_contains_required_fields(self):
        self.tx("expense", "seed", "50.00")
        text = self.client.get(FINANCIAL, {"format": "csv"}).content.decode("utf-8")
        reader = list(csv.reader(io.StringIO(text)))
        labels = {r[0] for r in reader if len(r) >= 2}
        self.assertTrue({"Report", "Generated At", "Farmer", "Period"} <= labels)
        farmer_row = next(r for r in reader if r and r[0] == "Farmer")
        self.assertEqual(farmer_row[1], "rama")

    # ---- farm summary ----
    def test_farm_summary_csv_lists_farms_and_crop_counts(self):
        self.crop  # ensure created
        Crop.objects.create(farm=self.farm, crop_name="Onion", season="rabi",
                            area=Decimal("1"), area_unit="acre", status="active")
        text = self.client.get(FARM_SUMMARY, {"format": "csv"}).content.decode("utf-8")
        cols = ["Farm", "Village", "District", "Area", "Unit", "Soil", "Crops", "Active Crops"]
        rows = data_rows(text, cols)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "Riverfield")
        self.assertEqual(rows[0][6], "2")  # crop count
        self.assertEqual(rows[0][7], "2")  # active crops

    # ---- crop performance ----
    def test_crop_performance_csv_income_expense_net_and_margin(self):
        self.tx("income", "crop_sale", "10000.00", farm=self.farm, crop=self.crop)
        self.tx("expense", "seed", "3000.00", farm=self.farm, crop=self.crop)
        self.tx("expense", "labor", "4000.00", farm=self.farm, crop=self.crop)
        text = self.client.get(CROP_PERF, {"format": "csv"}).content.decode("utf-8")
        cols = ["Crop", "Farm", "Season", "Area", "Unit", "Income", "Expense", "Net", "Margin"]
        rows = data_rows(text, cols)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row[5], "10000.00")
        self.assertEqual(row[6], "7000.00")
        self.assertEqual(row[7], "3000.00")
        self.assertIn("return on expense", row[8].lower())

    # ---- empty period handled ----
    def test_empty_period_csv_and_pdf_do_not_crash(self):
        csv_res = self.client.get(FINANCIAL, {"format": "csv",
                                              "date_from": (self.today - timedelta(days=5)).isoformat(),
                                              "date_to": self.today.isoformat()})
        self.assertEqual(csv_res.status_code, 200)
        self.assertEqual(data_rows(csv_res.content.decode("utf-8"), FINANCIAL_COLUMNS), [])
        pdf_res = self.client.get(CROP_PERF, {"format": "pdf"})
        self.assertEqual(pdf_res.status_code, 200)
        self.assertTrue(pdf_res.content.startswith(b"%PDF"))

    def test_date_filtered_financial_respects_period(self):
        self.tx("expense", "seed", "100.00", days_ago=60)
        self.tx("expense", "seed", "200.00", days_ago=5)
        res = self.client.get(FINANCIAL, {"format": "csv",
                                         "date_from": (self.today - timedelta(days=10)).isoformat()})
        rows = data_rows(res.content.decode("utf-8"), FINANCIAL_COLUMNS)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][6], "-200.00")
