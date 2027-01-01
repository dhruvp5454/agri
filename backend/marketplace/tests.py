from decimal import Decimal

from accounts.models import Role
from accounts.services import grant_role
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from marketplace.models import ListingInquiry, ListingReview, ProduceListing
from orders.models import Order


def make_listing(seller, quantity="100.00", price="1500.00", **overrides):
    defaults = dict(
        seller=seller, crop_name="Onion", quantity=Decimal(quantity),
        unit=ProduceListing.Unit.QUINTAL, price_per_unit=Decimal(price),
        location="Indore", state="Madhya Pradesh",
    )
    defaults.update(overrides)
    return ProduceListing.objects.create(**defaults)


class MarketplaceApiTests(TestCase):
    def setUp(self):
        cache.clear()  # the anon throttle bucket survives other tests in this process
        self.seller = User.objects.create_user("seller1", "s@example.com", "StrongPass!234")
        self.other = User.objects.create_user("buyer1", "b@example.com", "StrongPass!234")
        self.anon = APIClient()
        self.seller_client = APIClient()
        self.seller_client.force_authenticate(self.seller)
        self.other_client = APIClient()
        self.other_client.force_authenticate(self.other)

    def test_public_list_without_auth(self):
        make_listing(self.seller)
        res = self.anon.get("/api/v1/marketplace/listings/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["count"], 1)

    def test_public_retrieve_without_auth(self):
        listing = make_listing(self.seller)
        res = self.anon.get(f"/api/v1/marketplace/listings/{listing.id}/")
        self.assertEqual(res.status_code, 200)

    def test_serializer_never_exposes_contact_details(self):
        make_listing(self.seller)
        res = self.anon.get("/api/v1/marketplace/listings/")
        row = res.data["results"][0]
        self.assertEqual(row["seller_username"], "seller1")
        self.assertIn("seller_id", row)
        body = str(res.data)
        self.assertNotIn("s@example.com", body)
        self.assertNotIn("email", body)
        self.assertNotIn("phone", body)

    def test_create_requires_auth(self):
        res = self.anon.post("/api/v1/marketplace/listings/",
                             {"crop_name": "Wheat", "quantity": "10",
                              "price_per_unit": "2400", "location": "Karnal",
                              "state": "Haryana"}, format="json")
        self.assertEqual(res.status_code, 401)

    def test_owner_create_persists(self):
        res = self.seller_client.post("/api/v1/marketplace/listings/", {
            "crop_name": "Potato", "quantity": "50.00", "unit": "kg",
            "price_per_unit": "18.50", "location": "Agra", "state": "Uttar Pradesh",
            "description": "Fresh lot",
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        listing = ProduceListing.objects.get()
        self.assertEqual(listing.seller, self.seller)
        self.assertEqual(listing.status, "available")

    def test_non_owner_update_forbidden(self):
        listing = make_listing(self.seller)
        res = self.other_client.patch(f"/api/v1/marketplace/listings/{listing.id}/",
                                      {"price_per_unit": "10"}, format="json")
        self.assertIn(res.status_code, (403, 404))
        listing.refresh_from_db()
        self.assertEqual(listing.price_per_unit, Decimal("1500.00"))

    def test_non_owner_delete_forbidden(self):
        listing = make_listing(self.seller)
        res = self.other_client.delete(f"/api/v1/marketplace/listings/{listing.id}/")
        self.assertIn(res.status_code, (403, 404))
        self.assertTrue(ProduceListing.objects.filter(pk=listing.pk).exists())

    def test_owner_can_update(self):
        listing = make_listing(self.seller)
        res = self.seller_client.patch(f"/api/v1/marketplace/listings/{listing.id}/",
                                       {"price_per_unit": "1450.00"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        listing.refresh_from_db()
        self.assertEqual(listing.price_per_unit, Decimal("1450.00"))

    def test_quantity_and_price_validation(self):
        for bad in ({"quantity": "0"}, {"quantity": "-5"}, {"price_per_unit": "0"},
                    {"price_per_unit": "-1"}):
            payload = {"crop_name": "Onion", "quantity": "10", "price_per_unit": "100",
                       "location": "Indore", "state": "MP"}
            payload.update(bad)
            res = self.seller_client.post("/api/v1/marketplace/listings/", payload,
                                          format="json")
            self.assertEqual(res.status_code, 400, (bad, res.data))
        self.assertEqual(ProduceListing.objects.count(), 0)

    def test_available_quantity_subtracts_reserved_orders(self):
        from orders.models import Order

        listing = make_listing(self.seller, quantity="100.00")
        Order.objects.create(
            listing=listing, buyer=self.other, seller=self.seller,
            quantity=Decimal("30.00"), agreed_unit_price=Decimal("1500.00"),
            total=Decimal("45000.00"), status=Order.Status.ACCEPTED,
        )
        Order.objects.create(
            listing=listing, buyer=self.other, seller=self.seller,
            quantity=Decimal("10.00"), agreed_unit_price=Decimal("1500.00"),
            total=Decimal("15000.00"), status=Order.Status.CANCELLED,
        )
        res = self.anon.get(f"/api/v1/marketplace/listings/{listing.id}/")
        self.assertEqual(Decimal(res.data["available_quantity"]), Decimal("70.00"))

    def test_status_transitions(self):
        listing = make_listing(self.seller)
        for status in ("partially_sold", "sold_out"):
            res = self.seller_client.patch(
                f"/api/v1/marketplace/listings/{listing.id}/",
                {"status": status}, format="json")
            self.assertEqual(res.status_code, 200, res.data)
        res = self.seller_client.patch(f"/api/v1/marketplace/listings/{listing.id}/",
                                       {"status": "removed"}, format="json")
        self.assertEqual(res.status_code, 200)
        # removed listings cannot be relisted
        res = self.seller_client.patch(f"/api/v1/marketplace/listings/{listing.id}/",
                                       {"status": "available"}, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        # and are hidden from the public list
        res = self.anon.get("/api/v1/marketplace/listings/")
        self.assertEqual(res.data["count"], 0)

    def test_filters_and_ordering(self):
        make_listing(self.seller, price="1500", state="Madhya Pradesh", location="Indore")
        make_listing(self.seller, quantity="20", price="2400",
                     location="Karnal", state="Haryana")
        res = self.anon.get("/api/v1/marketplace/listings/", {"state": "Haryana"})
        self.assertEqual(res.data["count"], 1)
        res = self.anon.get("/api/v1/marketplace/listings/", {"location": "karnal"})
        self.assertEqual(res.data["count"], 1)
        res = self.anon.get("/api/v1/marketplace/listings/", {"ordering": "price_per_unit"})
        prices = [r["price_per_unit"] for r in res.data["results"]]
        self.assertEqual(Decimal(prices[0]), Decimal("1500.00"))


class InquiryTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user("seller2", "s2@example.com", "StrongPass!234")
        self.buyer = User.objects.create_user("buyer2", "b2@example.com", "StrongPass!234")
        self.stranger = User.objects.create_user("buyer3", "b3@example.com", "StrongPass!234")
        grant_role(self.buyer, Role.BUYER)
        grant_role(self.stranger, Role.BUYER)
        self.seller_client = APIClient()
        self.seller_client.force_authenticate(self.seller)
        self.buyer_client = APIClient()
        self.buyer_client.force_authenticate(self.buyer)
        self.stranger_client = APIClient()
        self.stranger_client.force_authenticate(self.stranger)
        self.listing = make_listing(self.seller)

    def ask(self, message="Is this lot graded and packed?", listing=None):
        return self.buyer_client.post("/api/v1/marketplace/inquiries/", {
            "listing": (listing or self.listing).id, "message": message,
        }, format="json")

    def test_buyer_asks_and_both_participants_see_the_thread(self):
        res = self.ask()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["listing_crop"], "Onion")
        self.assertEqual(res.data["buyer_username"], "buyer2")
        self.assertEqual(res.data["seller_username"], "seller2")
        self.assertEqual(res.data["status"], "open")

        self.assertEqual(self.buyer_client.get(
            "/api/v1/marketplace/inquiries/").data["count"], 1)
        self.assertEqual(self.seller_client.get(
            "/api/v1/marketplace/inquiries/").data["count"], 1)
        self.assertEqual(self.stranger_client.get(
            "/api/v1/marketplace/inquiries/").data["count"], 0)

    def test_asking_requires_the_buyer_workspace(self):
        res = self.seller_client.post("/api/v1/marketplace/inquiries/", {
            "listing": self.listing.id, "message": "Any discount?",
        }, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        self.assertFalse(ListingInquiry.objects.exists())

    def test_seller_cannot_inquire_about_own_listing(self):
        grant_role(self.seller, Role.BUYER)
        res = self.seller_client.post("/api/v1/marketplace/inquiries/", {
            "listing": self.listing.id, "message": "Any discount?",
        }, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("listing", res.data["error"]["errors"])

    def test_message_minimum_and_unavailable_listing(self):
        short = self.ask(message="hi")
        self.assertEqual(short.status_code, 400, short.data)
        sold = make_listing(self.seller, status=ProduceListing.Status.SOLD_OUT)
        unavailable = self.ask(listing=sold)
        self.assertEqual(unavailable.status_code, 400, unavailable.data)
        self.assertFalse(ListingInquiry.objects.exists())

    def test_only_the_seller_answers(self):
        inquiry = self.ask().data
        url = f"/api/v1/marketplace/inquiries/{inquiry['id']}/reply/"

        foreign = self.stranger_client.post(url, {"reply": "I can answer"}, format="json")
        self.assertEqual(foreign.status_code, 404, foreign.data)
        buyer_try = self.buyer_client.post(url, {"reply": "Answering myself"}, format="json")
        self.assertEqual(buyer_try.status_code, 403, buyer_try.data)
        self.assertEqual(buyer_try.data["error"]["code"], "not_your_inquiry")

        empty = self.seller_client.post(url, {"reply": " "}, format="json")
        self.assertEqual(empty.status_code, 400, empty.data)
        self.assertEqual(empty.data["error"]["code"], "reply_required")

        replied = self.seller_client.post(url, {"reply": "Yes, graded and packed."},
                                          format="json")
        self.assertEqual(replied.status_code, 200, replied.data)
        self.assertEqual(replied.data["status"], "answered")
        self.assertEqual(replied.data["reply"], "Yes, graded and packed.")
        self.assertIsNotNone(replied.data["replied_at"])

    def test_participants_can_close_and_outsiders_cannot_see_it(self):
        inquiry = self.ask().data
        url = f"/api/v1/marketplace/inquiries/{inquiry['id']}/close/"
        self.assertEqual(self.stranger_client.post(url, {}, format="json").status_code, 404)
        self.assertEqual(self.stranger_client.get(
            f"/api/v1/marketplace/inquiries/{inquiry['id']}/").status_code, 404)

        closed = self.buyer_client.post(url, {}, format="json")
        self.assertEqual(closed.status_code, 200, closed.data)
        self.assertEqual(closed.data["status"], "closed")

    def test_status_and_role_filters(self):
        self.ask()
        self.ask(message="Second question about delivery")
        self.assertEqual(self.buyer_client.get(
            "/api/v1/marketplace/inquiries/?role=buyer").data["count"], 2)
        self.assertEqual(self.seller_client.get(
            "/api/v1/marketplace/inquiries/?role=seller").data["count"], 2)
        self.assertEqual(self.seller_client.get(
            "/api/v1/marketplace/inquiries/?status=answered").data["count"], 0)


class ListingReviewTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user("seller3", "s3@example.com", "StrongPass!234")
        self.buyer = User.objects.create_user("buyer4", "b4@example.com", "StrongPass!234")
        self.other_buyer = User.objects.create_user("buyer5", "b5@example.com",
                                                    "StrongPass!234")
        grant_role(self.buyer, Role.BUYER)
        grant_role(self.other_buyer, Role.BUYER)
        self.seller_client = APIClient()
        self.seller_client.force_authenticate(self.seller)
        self.buyer_client = APIClient()
        self.buyer_client.force_authenticate(self.buyer)
        self.other_client = APIClient()
        self.other_client.force_authenticate(self.other_buyer)
        self.listing = make_listing(self.seller)

    def make_order(self, buyer=None, status=Order.Status.COMPLETED):
        return Order.objects.create(
            listing=self.listing, buyer=buyer or self.buyer, seller=self.seller,
            quantity=Decimal("10.00"), agreed_unit_price=Decimal("1500.00"),
            total=Decimal("15000.00"), status=status,
        )

    def review(self, order, **overrides):
        payload = {"order": order.id, "rating": 5, "comment": "Clean, graded onions",
                   **overrides}
        return self.buyer_client.post("/api/v1/marketplace/reviews/", payload, format="json")

    def test_buyer_reviews_a_completed_order(self):
        order = self.make_order()
        res = self.review(order)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["listing"], self.listing.id)
        self.assertEqual(res.data["listing_crop"], "Onion")
        self.assertEqual(res.data["buyer_username"], "buyer4")
        review = ListingReview.objects.get()
        self.assertEqual(review.seller, self.seller)
        self.assertEqual(review.buyer, self.buyer)

        public = APIClient().get(f"/api/v1/marketplace/listings/{self.listing.id}/")
        self.assertEqual(public.data["rating_average"], 5.0)
        self.assertEqual(public.data["review_count"], 1)

    def test_review_requires_own_completed_order_and_only_once(self):
        pending = self.make_order(status=Order.Status.PENDING)
        self.assertEqual(self.review(pending).status_code, 400)

        theirs = self.make_order(buyer=self.other_buyer)
        foreign = self.review(theirs)
        self.assertEqual(foreign.status_code, 400, foreign.data)
        self.assertIn("order", foreign.data["error"]["errors"])

        mine = self.make_order()
        self.assertEqual(self.review(mine).status_code, 201)
        duplicate = self.review(mine)
        self.assertEqual(duplicate.status_code, 400, duplicate.data)
        self.assertIn("already", str(duplicate.data).lower())
        self.assertEqual(ListingReview.objects.count(), 1)

    def test_rating_bounds_are_enforced(self):
        for rating in (0, 6):
            order = self.make_order()
            res = self.review(order, rating=rating)
            self.assertEqual(res.status_code, 400, res.data)
        self.assertFalse(ListingReview.objects.exists())

    def test_seller_reply_owner_only(self):
        review = self.review(self.make_order()).data
        url = f"/api/v1/marketplace/reviews/{review['id']}/reply/"

        self.assertEqual(self.buyer_client.post(
            url, {"reply": "Thanks"}, format="json").status_code, 403)
        self.assertEqual(self.other_client.post(
            url, {"reply": "Thanks"}, format="json").status_code, 403)

        empty = self.seller_client.post(url, {"reply": ""}, format="json")
        self.assertEqual(empty.status_code, 400, empty.data)
        self.assertEqual(empty.data["error"]["code"], "reply_required")

        reply = self.seller_client.post(url, {"reply": "Glad it arrived well."},
                                        format="json")
        self.assertEqual(reply.status_code, 200, reply.data)
        self.assertEqual(reply.data["seller_reply"], "Glad it arrived well.")

    def test_filters_by_listing_seller_and_reviewer(self):
        self.review(self.make_order())
        self.assertEqual(self.buyer_client.get(
            "/api/v1/marketplace/reviews/?mine=1").data["count"], 1)
        self.assertEqual(self.other_client.get(
            "/api/v1/marketplace/reviews/?mine=1").data["count"], 0)
        self.assertEqual(self.other_client.get(
            "/api/v1/marketplace/reviews/?listing=" + str(self.listing.id)
        ).data["count"], 1)
        self.assertEqual(self.seller_client.get(
            "/api/v1/marketplace/reviews/?seller=" + str(self.seller.id)
        ).data["count"], 1)
