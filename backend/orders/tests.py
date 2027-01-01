from decimal import Decimal

from accounts.models import Role
from accounts.services import grant_role
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from marketplace.models import ProduceListing
from notifications.models import Notification
from orders.models import PAYMENT_NOTE, DeliveryAddress, Order, OrderStatusEvent


def make_listing(seller, quantity="100.00"):
    return ProduceListing.objects.create(
        seller=seller, crop_name="Onion", quantity=Decimal(quantity),
        unit=ProduceListing.Unit.QUINTAL, price_per_unit=Decimal("1500.00"),
        location="Indore", state="Madhya Pradesh",
    )


class OrderApiTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user("grower", "g@example.com", "StrongPass!234")
        self.buyer = User.objects.create_user("shopkeeper", "k@example.com", "StrongPass!234")
        self.stranger = User.objects.create_user("nobody", "n@example.com", "StrongPass!234")
        # Ordering is a Buyer-workspace action; the seller holds one too so the
        # "cannot buy your own listing" rule is a real validation test, not a 403.
        grant_role(self.buyer, Role.BUYER)
        grant_role(self.seller, Role.BUYER)
        self.seller_client = APIClient()
        self.seller_client.force_authenticate(self.seller)
        self.buyer_client = APIClient()
        self.buyer_client.force_authenticate(self.buyer)
        self.stranger_client = APIClient()
        self.stranger_client.force_authenticate(self.stranger)
        self.listing = make_listing(self.seller)

    def post_order(self, client, quantity, listing=None):
        return client.post("/api/v1/orders/", {
            "listing": (listing or self.listing).id, "quantity": quantity,
            "buyer_message": "Hi",
        }, format="json")

    def test_requires_auth(self):
        res = APIClient().get("/api/v1/orders/")
        self.assertEqual(res.status_code, 401)

    def test_ordering_without_the_buyer_workspace_is_forbidden(self):
        res = self.stranger_client.post("/api/v1/orders/", {
            "listing": self.listing.id, "quantity": "10.00",
        }, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        self.assertIn("Buyer", res.data["error"]["message"])
        self.assertFalse(Order.objects.exists())

    def test_create_snapshots_price_and_denormalizes_seller(self):
        res = self.post_order(self.buyer_client, "40.00")
        self.assertEqual(res.status_code, 201, res.data)
        order = Order.objects.get(pk=res.data["id"])
        self.assertEqual(order.seller_id, self.seller.id)
        self.assertEqual(order.buyer_id, self.buyer.id)
        self.assertEqual(order.agreed_unit_price, Decimal("1500.00"))
        self.assertEqual(order.total, Decimal("60000.00"))
        self.assertEqual(order.status, "pending")
        self.assertEqual(res.data["payment_note"], PAYMENT_NOTE)

    def test_buyer_cannot_order_own_listing(self):
        res = self.post_order(self.seller_client, "10.00")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertFalse(Order.objects.exists())

    def test_create_on_unavailable_listing_rejected(self):
        self.listing.status = ProduceListing.Status.SOLD_OUT
        self.listing.save(update_fields=["status"])
        res = self.post_order(self.buyer_client, "10.00")
        self.assertEqual(res.status_code, 400)

    def test_oversubscription_blocked_second_order(self):
        res1 = self.post_order(self.buyer_client, "60.00")
        self.assertEqual(res1.status_code, 201)
        # a different buyer trying to take the remaining 40 as 60 must fail
        third = User.objects.create_user("third", "t@example.com", "StrongPass!234")
        grant_role(third, Role.BUYER)
        client3 = APIClient()
        client3.force_authenticate(third)
        res = self.post_order(client3, "60.00")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Order.objects.count(), 1)

    def test_quantity_over_available_rejected_and_atomic(self):
        res = self.post_order(self.buyer_client, "150.00")
        self.assertEqual(res.status_code, 400)
        self.assertFalse(Order.objects.exists())
        self.assertFalse(OrderStatusEvent.objects.exists())
        self.assertFalse(Notification.objects.exists())

    def test_lists_only_own_orders(self):
        self.post_order(self.buyer_client, "10.00")
        res = self.buyer_client.get("/api/v1/orders/")
        self.assertEqual(res.data["count"], 1)
        res = self.seller_client.get("/api/v1/orders/")
        self.assertEqual(res.data["count"], 1)
        res = self.stranger_client.get("/api/v1/orders/")
        self.assertEqual(res.data["count"], 0)

    def test_stranger_cannot_retrieve_order(self):
        res = self.post_order(self.buyer_client, "10.00")
        res = self.stranger_client.get(f"/api/v1/orders/{res.data['id']}/")
        self.assertEqual(res.status_code, 404)

    def test_accept_by_seller_records_event_and_notifies(self):
        res = self.post_order(self.buyer_client, "10.00")
        oid = res.data["id"]
        Notification.objects.all().delete()
        res = self.seller_client.post(f"/api/v1/orders/{oid}/accept/", {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        order = Order.objects.get(pk=oid)
        self.assertEqual(order.status, "accepted")
        events = list(order.status_events.values_list("from_status", "to_status"))
        self.assertIn(("", "pending"), events)
        self.assertIn(("pending", "accepted"), events)
        self.assertTrue(Notification.objects.filter(user=self.buyer, category="order").exists())

    def test_only_seller_can_accept(self):
        res = self.post_order(self.buyer_client, "10.00")
        res = self.buyer_client.post(f"/api/v1/orders/{res.data['id']}/accept/", {}, format="json")
        self.assertEqual(res.status_code, 403)

    def test_invalid_transitions_rejected(self):
        res = self.post_order(self.buyer_client, "10.00")
        oid = res.data["id"]
        # complete straight from pending -> 400
        res = self.seller_client.post(f"/api/v1/orders/{oid}/complete/", {}, format="json")
        self.assertEqual(res.status_code, 400)
        # accept, then accept again -> 400 (accepted -> accepted illegal)
        self.seller_client.post(f"/api/v1/orders/{oid}/accept/", {}, format="json")
        res = self.seller_client.post(f"/api/v1/orders/{oid}/accept/", {}, format="json")
        self.assertEqual(res.status_code, 400)
        # cancel after acceptance -> 400
        res = self.buyer_client.post(f"/api/v1/orders/{oid}/cancel/", {}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_cancel_only_while_pending(self):
        res = self.post_order(self.buyer_client, "10.00")
        oid = res.data["id"]
        res = self.buyer_client.post(f"/api/v1/orders/{oid}/cancel/", {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        order = Order.objects.get(pk=oid)
        self.assertEqual(order.status, "cancelled")
        self.assertIn(("pending", "cancelled"),
                      list(order.status_events.values_list("from_status", "to_status")))

    def test_accept_blocked_when_listing_sold_out(self):
        res = self.post_order(self.buyer_client, "10.00")
        oid = res.data["id"]
        self.listing.status = ProduceListing.Status.SOLD_OUT
        self.listing.save(update_fields=["status"])
        res = self.seller_client.post(f"/api/v1/orders/{oid}/accept/", {}, format="json")
        self.assertEqual(res.status_code, 400)
        order = Order.objects.get(pk=oid)
        self.assertEqual(order.status, "pending")
        self.assertFalse(order.status_events.filter(to_status="accepted").exists())

    def test_reject_then_notify_and_terminal(self):
        res = self.post_order(self.buyer_client, "10.00")
        oid = res.data["id"]
        res = self.seller_client.post(f"/api/v1/orders/{oid}/reject/", {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(Notification.objects.filter(
            user=self.buyer, title="Order rejected").exists())
        res = self.seller_client.post(f"/api/v1/orders/{oid}/accept/", {}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_serializer_exposes_counterparty_username_only(self):
        self.post_order(self.buyer_client, "10.00")
        res = self.seller_client.get("/api/v1/orders/")
        row = res.data["results"][0]
        self.assertEqual(row["buyer_username"], "shopkeeper")
        self.assertNotIn("buyer_email", row)
        body = str(res.data)
        self.assertNotIn("k@example.com", body)


class DeliveryAddressTests(TestCase):
    def setUp(self):
        self.seller = User.objects.create_user("grower2", "g2@example.com", "StrongPass!234")
        self.buyer = User.objects.create_user("shopkeeper2", "k2@example.com",
                                              "StrongPass!234")
        self.other = User.objects.create_user("shopkeeper3", "k3@example.com",
                                              "StrongPass!234")
        grant_role(self.buyer, Role.BUYER)
        grant_role(self.other, Role.BUYER)
        self.buyer_client = APIClient()
        self.buyer_client.force_authenticate(self.buyer)
        self.other_client = APIClient()
        self.other_client.force_authenticate(self.other)
        self.listing = make_listing(self.seller)

    def address(self, client=None, **overrides):
        payload = {
            "label": "Farm office", "recipient_name": "Rama Patel",
            "phone": "9876543210", "line1": "12 Market Road",
            "line2": "Near the mandi", "city": "Anand", "state": "Gujarat",
            "pincode": "388001",
            **overrides,
        }
        return (client or self.buyer_client).post(
            "/api/v1/delivery-addresses/", payload, format="json")

    def test_first_address_becomes_default_and_second_does_not(self):
        first = self.address()
        self.assertEqual(first.status_code, 201, first.data)
        self.assertTrue(first.data["is_default"])
        self.assertEqual(first.data["full_address"],
                         "12 Market Road, Near the mandi, Anand, Gujarat, 388001")

        second = self.address(label="Home", city="Vadodara")
        self.assertEqual(second.status_code, 201, second.data)
        self.assertFalse(second.data["is_default"])
        self.assertTrue(DeliveryAddress.objects.get(pk=first.data["id"]).is_default)

        rows = self.buyer_client.get("/api/v1/delivery-addresses/").data["results"]
        self.assertEqual(rows[0]["id"], first.data["id"])  # default sorts first

    def test_explicit_default_moves_the_flag(self):
        first = self.address().data
        second = self.address(label="Home", is_default=True).data
        self.assertTrue(second["is_default"])
        self.assertFalse(DeliveryAddress.objects.get(pk=first["id"]).is_default)

        moved = self.buyer_client.post(
            f"/api/v1/delivery-addresses/{first['id']}/make-default/")
        self.assertEqual(moved.status_code, 200, moved.data)
        self.assertTrue(DeliveryAddress.objects.get(pk=first["id"]).is_default)
        self.assertFalse(DeliveryAddress.objects.get(pk=second["id"]).is_default)

        patched = self.buyer_client.patch(
            f"/api/v1/delivery-addresses/{second['id']}/", {"is_default": True},
            format="json")
        self.assertEqual(patched.status_code, 200, patched.data)
        self.assertFalse(DeliveryAddress.objects.get(pk=first["id"]).is_default)

    def test_phone_and_pincode_validation(self):
        for phone in ("", "abcdefgh", "12345", "1234567890123456"):
            res = self.address(phone=phone)
            self.assertEqual(res.status_code, 400, (phone, res.data))
        for pincode in ("12345", "1234567", "38800A"):
            res = self.address(pincode=pincode)
            self.assertEqual(res.status_code, 400, (pincode, res.data))
        self.assertFalse(DeliveryAddress.objects.exists())

    def test_addresses_are_private_to_their_owner(self):
        mine = self.address().data
        self.assertEqual(self.other_client.get(
            "/api/v1/delivery-addresses/").data["count"], 0)
        url = f"/api/v1/delivery-addresses/{mine['id']}/"
        self.assertEqual(self.other_client.get(url).status_code, 404)
        self.assertEqual(self.other_client.patch(
            url, {"city": "Surat"}, format="json").status_code, 404)
        self.assertEqual(self.other_client.delete(url).status_code, 404)
        self.assertEqual(self.other_client.post(
            url + "make-default/").status_code, 404)
        self.assertEqual(DeliveryAddress.objects.get().city, "Anand")

    def test_order_snapshots_the_chosen_address(self):
        address = self.address().data
        res = self.buyer_client.post("/api/v1/orders/", {
            "listing": self.listing.id, "quantity": "10.00",
            "delivery_address": address["id"],
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["delivery_address"], address["id"])
        self.assertEqual(res.data["delivery_address_label"], "Farm office")
        self.assertEqual(res.data["delivery_name"], "Rama Patel")
        self.assertEqual(res.data["delivery_phone"], "9876543210")
        self.assertIn("12 Market Road", res.data["delivery_address_text"])

        self.buyer_client.patch(f"/api/v1/delivery-addresses/{address['id']}/", {
            "line1": "99 New Road", "city": "Surat",
        }, format="json")
        order = Order.objects.get(pk=res.data["id"])
        self.assertIn("12 Market Road", order.delivery_address_text)
        self.assertNotIn("99 New Road", order.delivery_address_text)
        self.assertEqual(order.delivery_address_id, address["id"])

    def test_foreign_address_is_rejected_without_creating_an_order(self):
        foreign = self.address(client=self.other_client).data
        res = self.buyer_client.post("/api/v1/orders/", {
            "listing": self.listing.id, "quantity": "5.00",
            "delivery_address": foreign["id"],
        }, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertEqual(res.data["error"]["code"], "invalid_address")
        self.assertFalse(Order.objects.exists())

    def test_deleting_the_address_keeps_the_order_snapshot(self):
        address = self.address().data
        order = self.buyer_client.post("/api/v1/orders/", {
            "listing": self.listing.id, "quantity": "3.00",
            "delivery_address": address["id"],
        }, format="json").data
        self.assertEqual(self.buyer_client.delete(
            f"/api/v1/delivery-addresses/{address['id']}/").status_code, 204)
        stored = Order.objects.get(pk=order["id"])
        self.assertIsNone(stored.delivery_address_id)
        self.assertIn("12 Market Road", stored.delivery_address_text)
        self.assertEqual(stored.delivery_name, "Rama Patel")
