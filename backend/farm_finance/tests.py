from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from crops.models import Crop
from farm_finance.models import Transaction
from farms.models import Farm

URL = "/api/v1/finance/transactions/"


class TransactionApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.farm = Farm.objects.create(owner=self.user, name="Riverfield",
                                        location="Anand", area=Decimal("4.5"), area_unit="acre")
        self.crop = Crop.objects.create(farm=self.farm, crop_name="Wheat", variety="HD-2967",
                                        season="rabi", area=Decimal("2"), area_unit="acre")
        self.today = timezone.localdate()

    def payload(self, **over):
        data = {
            "type": "expense", "category": "seed", "amount": "1500.00",
            "date": (self.today - timedelta(days=3)).isoformat(),
            "description": "wheat seed purchase",
            "farm": self.farm.id, "crop": self.crop.id,
        }
        data.update(over)
        return data

    # ---- auth / CRUD / isolation ----
    def test_unauthenticated_cannot_access(self):
        anon = APIClient()
        self.assertEqual(anon.get(URL).status_code, 401)

    def test_create_persists_and_scopes_to_farmer(self):
        res = self.client.post(URL, self.payload(), format="json")
        self.assertEqual(res.status_code, 201, res.data)
        tx = Transaction.objects.get()
        self.assertEqual(tx.farmer, self.user)
        self.assertEqual(tx.amount, Decimal("1500.00"))

    def test_update_and_delete(self):
        tx = Transaction.objects.create(farmer=self.user, type="income",
                                         category="crop_sale", amount=Decimal("9000"),
                                         date=self.today)
        res = self.client.patch(f"{URL}{tx.id}/", {"amount": "9500.00"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        tx.refresh_from_db()
        self.assertEqual(tx.amount, Decimal("9500.00"))
        self.assertEqual(self.client.delete(f"{URL}{tx.id}/").status_code, 204)
        self.assertFalse(Transaction.objects.filter(id=tx.id).exists())

    def test_ownership_isolation_other_users_rows_absent(self):
        Transaction.objects.create(farmer=self.other, type="income", category="other_income",
                                   amount=Decimal("777"), date=self.today)
        res = self.client.get(URL)
        self.assertEqual(res.data["count"], 0)

    # ---- money validation ----
    def test_rejects_non_positive_amount(self):
        for bad in ("-5.00", "0", "0.00"):
            res = self.client.post(URL, self.payload(amount=bad), format="json")
            self.assertEqual(res.status_code, 400, f"amount={bad}")

    def test_rejects_more_than_two_decimals(self):
        res = self.client.post(URL, self.payload(amount="100.999"), format="json")
        self.assertEqual(res.status_code, 400)

    def test_rejects_category_type_mismatch(self):
        res = self.client.post(URL, self.payload(type="income", category="seed"), format="json")
        self.assertEqual(res.status_code, 400)

    def test_rejects_far_future_date(self):
        res = self.client.post(URL, self.payload(
            date=(self.today + timedelta(days=400)).isoformat()), format="json")
        self.assertEqual(res.status_code, 400)

    def test_allows_recent_future_date(self):
        res = self.client.post(URL, self.payload(
            date=(self.today + timedelta(days=10)).isoformat()), format="json")
        self.assertEqual(res.status_code, 201, res.data)

    # ---- filters / search / ordering / pagination ----
    def test_filters_by_type_category_date_and_search(self):
        Transaction.objects.create(farmer=self.user, type="income", category="crop_sale",
                                   amount=Decimal("5000"), date=self.today - timedelta(days=40),
                                   description="wheat sold at mandi")
        Transaction.objects.create(farmer=self.user, type="expense", category="labor",
                                   amount=Decimal("1200"), date=self.today - timedelta(days=10),
                                   description="harvest labour")
        Transaction.objects.create(farmer=self.user, type="expense", category="fertilizer",
                                   amount=Decimal("800"), date=self.today - timedelta(days=5),
                                   description="urea")

        self.assertEqual(self.client.get(URL, {"type": "expense"}).data["count"], 2)
        self.assertEqual(self.client.get(URL, {"category": "labor"}).data["count"], 1)
        self.assertEqual(self.client.get(URL, {"search": "urea"}).data["count"], 1)
        rng = {"date_from": (self.today - timedelta(days=15)).isoformat(),
               "date_to": self.today.isoformat()}
        self.assertEqual(self.client.get(URL, rng).data["count"], 2)

    def test_filter_by_farm_and_crop(self):
        Transaction.objects.create(farmer=self.user, farm=self.farm, crop=self.crop,
                                   type="expense", category="seed", amount=Decimal("500"),
                                   date=self.today)
        Transaction.objects.create(farmer=self.user, type="expense", category="other",
                                   amount=Decimal("100"), date=self.today)
        self.assertEqual(self.client.get(URL, {"farm": self.farm.id}).data["count"], 1)
        self.assertEqual(self.client.get(URL, {"crop": self.crop.id}).data["count"], 1)

    def test_ordering_and_pagination(self):
        for i in range(3):
            Transaction.objects.create(farmer=self.user, type="expense", category="other",
                                       amount=Decimal(100 * (i + 1)), date=self.today)
        res = self.client.get(URL, {"ordering": "amount", "page_size": "2"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 3)
        self.assertEqual(len(res.data["results"]), 2)
        self.assertEqual(res.data["results"][0]["amount"], "100.00")
