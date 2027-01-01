from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from accounts.models import Role
from accounts.services import grant_role, revoke_role
from notifications.models import Notification
from warehouse import services
from warehouse.dashboard import build as build_warehouse_dashboard
from warehouse.models import StorageBooking, StorageFacility
from warehouse.serializers import StorageFacilitySerializer

FACILITIES = "/api/v1/storage/facilities/"
BOOKINGS = "/api/v1/storage/bookings/"
TODAY = timezone.localdate()


def make_facility(owner, **overrides):
    defaults = dict(
        owner=owner, name="Nasik Cold Store", location="Nasik", state="Maharashtra",
        facility_type=StorageFacility.FacilityType.COLD,
        capacity_tonnes=Decimal("10.00"), rate_per_tonne_day=Decimal("12.50"),
    )
    defaults.update(overrides)
    return StorageFacility.objects.create(**defaults)


def make_booking(facility, depositor, status, quantity="3.00", deposit_date=None):
    return StorageBooking.objects.create(
        facility=facility, depositor=depositor, commodity="Onion",
        quantity_tonnes=Decimal(quantity),
        deposit_date=deposit_date or timezone.localdate(), status=status,
    )


def metrics_of(payload):
    return {item["key"]: item for item in payload["metrics"]}


class StorageFacilityApiTests(TestCase):
    def setUp(self):
        self.operator = User.objects.create_user("godown", "g@example.com", "StrongPass!234")
        self.farmer = User.objects.create_user("farmer", "f@example.com", "StrongPass!234")
        self.stranger = User.objects.create_user("other", "o@example.com", "StrongPass!234")
        grant_role(self.operator, Role.WAREHOUSE)
        self.operator_client = APIClient()
        self.operator_client.force_authenticate(self.operator)
        self.farmer_client = APIClient()
        self.farmer_client.force_authenticate(self.farmer)
        self.stranger_client = APIClient()
        self.stranger_client.force_authenticate(self.stranger)

    @staticmethod
    def names(response):
        return [row["name"] for row in response.data["results"]]

    def facility_payload(self, facility):
        response = APIClient().get(f"{FACILITIES}{facility.id}/")
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def test_public_list_reports_free_tonnes_from_real_bookings(self):
        facility = make_facility(self.operator)
        make_booking(facility, self.farmer, StorageBooking.Status.STORED, quantity="3.00")
        make_booking(facility, self.farmer, StorageBooking.Status.APPROVED, quantity="1.50")
        # An unapproved request reserves nothing, so it must not reduce the figure.
        make_booking(facility, self.farmer, StorageBooking.Status.REQUESTED, quantity="9.00")
        response = APIClient().get(FACILITIES)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["count"], 1)
        row = response.data["results"][0]
        self.assertEqual(float(row["used_tonnes"]), 4.5)
        self.assertEqual(float(row["free_tonnes"]), 5.5)
        detail = self.facility_payload(facility)
        self.assertEqual(float(detail["free_tonnes"]), 5.5)
        self.assertEqual(detail["owner_username"], "godown")

    def test_farmer_cannot_open_the_warehouse_workspace(self):
        response = self.farmer_client.post(FACILITIES, {
            "name": "Kisan Godown", "location": "Pune", "state": "Maharashtra",
            "facility_type": "ambient", "capacity_tonnes": "50.00",
            "rate_per_tonne_day": "4.00",
        }, format="json")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertIn("Warehouse Operator", response.data["error"]["message"])
        self.assertFalse(StorageFacility.objects.exists())

    def test_create_without_auth_is_rejected(self):
        self.assertEqual(APIClient().post(FACILITIES, {"name": "X"}, format="json").status_code,
                         401)

    def test_operator_create_owns_the_site_and_starts_full_of_space(self):
        response = self.operator_client.post(FACILITIES, {
            "name": "Kisan Godown", "location": "Pune", "state": "Maharashtra",
            "facility_type": "ambient", "capacity_tonnes": "50.00",
            "rate_per_tonne_day": "4.00", "power_backup_hours": "6.0",
            "certification": "FSSAI 1234",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        facility = StorageFacility.objects.get()
        self.assertEqual(facility.owner, self.operator)
        # A bare instance has no SQL annotation, so the serializer's aggregate fallback
        # still reports the whole site free.
        self.assertEqual(float(response.data["free_tonnes"]), 50.0)
        self.assertIn("never verifies",
                      StorageFacilitySerializer().fields["certification"].help_text)

    def test_capacity_and_rate_validation(self):
        for bad_capacity in ("0", "-5"):
            response = self.operator_client.post(FACILITIES, {
                "name": "Hall", "location": "Nagpur", "state": "Maharashtra",
                "facility_type": "cold", "capacity_tonnes": bad_capacity,
                "rate_per_tonne_day": "12.50",
            }, format="json")
            self.assertEqual(response.status_code, 400, response.data)
        response = self.operator_client.post(FACILITIES, {
            "name": "Hall", "location": "Nagpur", "state": "Maharashtra",
            "facility_type": "cold", "capacity_tonnes": "10.00", "rate_per_tonne_day": "0",
        }, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertEqual(StorageFacility.objects.count(), 0)

    def test_power_backup_hours_is_optional(self):
        response = self.operator_client.post(FACILITIES, {
            "name": "Hall", "location": "Nagpur", "state": "Maharashtra",
            "facility_type": "hermetic", "capacity_tonnes": "10.00", "rate_per_tonne_day": "3.00",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertIsNone(response.data["power_backup_hours"])

    def test_non_owner_cannot_edit_or_delete(self):
        facility = make_facility(self.operator)
        response = self.stranger_client.patch(f"{FACILITIES}{facility.id}/",
                                              {"capacity_tonnes": "99.00"}, format="json")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(self.stranger_client.delete(f"{FACILITIES}{facility.id}/").status_code,
                         403)
        facility.refresh_from_db()
        self.assertEqual(facility.capacity_tonnes, Decimal("10.00"))

    def test_owner_can_update_and_delete(self):
        facility = make_facility(self.operator)
        response = self.operator_client.patch(
            f"{FACILITIES}{facility.id}/", {"status": StorageFacility.Status.MAINTENANCE},
            format="json")
        self.assertEqual(response.status_code, 200, response.data)
        facility.refresh_from_db()
        self.assertEqual(facility.status, StorageFacility.Status.MAINTENANCE)
        self.assertEqual(
            self.operator_client.delete(f"{FACILITIES}{facility.id}/").status_code, 204)

    def test_filters_and_min_free_tonnes_use_real_capacity(self):
        tight = make_facility(self.operator, name="Tight Store")
        roomy = make_facility(self.operator, name="Roomy Store", location="Rajkot",
                              state="Gujarat", facility_type=StorageFacility.FacilityType.AMBIENT,
                              capacity_tonnes=Decimal("20.00"))
        make_booking(tight, self.farmer, StorageBooking.Status.STORED, quantity="9.00")
        make_booking(roomy, self.farmer, StorageBooking.Status.APPROVED, quantity="2.00")

        # 18 t free at Roomy Store, 1 t at Tight Store.
        self.assertEqual(self.names(APIClient().get(FACILITIES, {"min_free_tonnes": "10"})),
                         ["Roomy Store"])
        self.assertEqual(sorted(self.names(APIClient().get(FACILITIES, {"min_free_tonnes": "1"}))),
                         ["Roomy Store", "Tight Store"])
        self.assertEqual(self.names(APIClient().get(FACILITIES, {"state": "gujarat"})),
                         ["Roomy Store"])
        self.assertEqual(self.names(APIClient().get(FACILITIES, {"facility_type": "cold"})),
                         ["Tight Store"])
        self.assertEqual(self.names(APIClient().get(FACILITIES, {"search": "nasik"})),
                         ["Tight Store"])
        tight.status = StorageFacility.Status.MAINTENANCE
        tight.save(update_fields=["status"])
        self.assertEqual(self.names(APIClient().get(FACILITIES, {"status": "available"})),
                         ["Roomy Store"])

    def test_min_free_tonnes_must_be_a_number(self):
        make_facility(self.operator)
        response = APIClient().get(FACILITIES, {"min_free_tonnes": "lots"})
        self.assertEqual(response.status_code, 400, response.data)


class StorageBookingFlowTests(TestCase):
    def setUp(self):
        self.operator = User.objects.create_user("godown2", "g2@example.com", "StrongPass!234")
        self.depositor = User.objects.create_user("grower2", "r2@example.com", "StrongPass!234")
        self.stranger = User.objects.create_user("third2", "t2@example.com", "StrongPass!234")
        self.admin = User.objects.create_user("desk-admin", "a@example.com", "StrongPass!234")
        grant_role(self.operator, Role.WAREHOUSE)
        grant_role(self.admin, Role.ADMIN)
        self.operator_client = APIClient()
        self.operator_client.force_authenticate(self.operator)
        self.depositor_client = APIClient()
        self.depositor_client.force_authenticate(self.depositor)
        self.stranger_client = APIClient()
        self.stranger_client.force_authenticate(self.stranger)
        self.admin_client = APIClient()
        self.admin_client.force_authenticate(self.admin)
        self.facility = make_facility(self.operator)
        self.today = timezone.localdate()

    def book(self, client, quantity="3.00", deposit_date=None, expected_release=None,
             facility="skip"):
        return client.post(BOOKINGS, {
            "facility": self.facility.id if facility == "skip" else facility,
            "commodity": "Onion", "quantity_tonnes": quantity,
            "deposit_date": (deposit_date or self.today).isoformat(),
            "expected_release_date": expected_release.isoformat() if expected_release else None,
            "message": "need space after harvest",
        }, format="json")

    def act(self, client, booking, verb):
        booking_id = booking["id"] if isinstance(booking, dict) else booking.pk
        return client.post(f"{BOOKINGS}{booking_id}/{verb}/", {}, format="json")

    def free_tonnes(self):
        return float(APIClient().get(f"{FACILITIES}{self.facility.id}/").data["free_tonnes"])

    def test_deposit_is_readable_by_both_sides_and_nobody_else(self):
        response = self.book(self.depositor_client)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "requested")
        self.assertEqual(response.data["status_display"], "Requested")
        self.assertEqual(response.data["facility_name"], "Nasik Cold Store")
        self.assertEqual(response.data["facility_state"], "Maharashtra")
        self.assertEqual(response.data["facility_owner_username"], "godown2")
        self.assertEqual(response.data["depositor_username"], "grower2")
        self.assertIsNone(response.data["charges"])
        self.assertIsNone(response.data["storage_days"])
        self.assertEqual(self.depositor_client.get(BOOKINGS).data["count"], 1)
        self.assertEqual(self.operator_client.get(BOOKINGS).data["count"], 1)
        self.assertEqual(self.admin_client.get(BOOKINGS).data["count"], 1)
        self.assertEqual(self.stranger_client.get(BOOKINGS).data["count"], 0)
        missing = self.stranger_client.get(f"{BOOKINGS}{response.data['id']}/")
        self.assertEqual(missing.status_code, 404, missing.data)

    def test_booking_notifies_the_facility_owner(self):
        self.book(self.depositor_client, quantity="2.00")
        note = Notification.objects.get(user=self.operator)
        self.assertEqual(note.category, "booking")
        self.assertIn("2.00 t of Onion", note.message)
        self.assertIn("10.00 t free of 10.00 t", note.message)

    def test_over_capacity_request_is_rejected_with_the_real_numbers(self):
        make_booking(self.facility, self.stranger, StorageBooking.Status.STORED, quantity="8.00")
        response = self.book(self.depositor_client, quantity="3.00")
        self.assertEqual(response.status_code, 400, response.data)
        message = str(response.data["error"]["errors"]["quantity_tonnes"])
        self.assertIn("Nasik Cold Store has 10.00 t of space", message)
        self.assertIn("8.00 t is already stored", message)
        self.assertIn("leaving 2.00 t free", message)
        self.assertIn("Cannot accept 3.00 t", message)
        self.assertEqual(StorageBooking.objects.filter(status="requested").count(), 0)

    def test_request_validation(self):
        response = self.book(self.depositor_client, deposit_date=self.today - timedelta(days=1))
        self.assertEqual(response.status_code, 400, response.data)
        response = self.book(self.depositor_client, expected_release=self.today - timedelta(days=2))
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("expected_release_date", response.data["error"]["errors"])
        response = self.book(self.depositor_client, quantity="0")
        self.assertEqual(response.status_code, 400, response.data)
        shut = make_facility(self.operator, name="Shut Store",
                            status=StorageFacility.Status.MAINTENANCE)
        response = self.book(self.depositor_client, facility=shut.id)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("not open for deposits", str(response.data))
        self.assertEqual(StorageBooking.objects.count(), 0)

    def test_service_rejects_a_missing_facility(self):
        with self.assertRaises(ValidationError) as ctx:
            services.book_storage(depositor=self.depositor, facility_id=999999,
                                  commodity="Potato", quantity_tonnes=Decimal("1.00"),
                                  deposit_date=self.today)
        self.assertIn("not found", str(ctx.exception))

    def test_facility_usage_reports_the_stored_numbers(self):
        make_booking(self.facility, self.depositor, StorageBooking.Status.STORED, quantity="3.00")
        self.assertEqual(services.facility_usage(self.facility), {
            "used_tonnes": Decimal("3.00"),
            "capacity_tonnes": Decimal("10.00"),
            "free_tonnes": Decimal("7.00"),
        })

    def test_only_an_account_holding_the_farmer_workspace_can_deposit(self):
        # Every account is created with the baseline Farmer workspace, so the honest way to
        # prove the gate bites is to take that grant away from one account.
        buyer = User.objects.create_user("trader", "b@example.com", "StrongPass!234")
        revoke_role(buyer, Role.FARMER)
        grant_role(buyer, Role.BUYER)
        buyer_client = APIClient()
        buyer_client.force_authenticate(buyer)
        response = buyer_client.post(BOOKINGS, {
            "facility": self.facility.id, "commodity": "Potato", "quantity_tonnes": "1.00",
            "deposit_date": self.today.isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertIn("Farmer", response.data["error"]["message"])
        self.assertFalse(StorageBooking.objects.exists())

    def test_approval_drops_free_capacity_by_exactly_the_booked_tonnes(self):
        created = self.book(self.depositor_client, quantity="3.00")
        self.assertEqual(created.status_code, 201, created.data)
        before = self.free_tonnes()
        self.assertEqual(before, 10.0)
        approved = self.act(self.operator_client, created.data, "approve")
        self.assertEqual(approved.status_code, 200, approved.data)
        self.assertAlmostEqual(before - self.free_tonnes(), 3.0, places=2)
        self.assertEqual(self.free_tonnes(), 7.0)
        # checking in changes nothing, releasing hands the space back
        self.assertEqual(self.act(self.operator_client, approved.data, "check_in").status_code,
                         200)
        self.assertEqual(self.free_tonnes(), 7.0)
        self.assertEqual(self.act(self.operator_client, approved.data, "release").status_code, 200)
        self.assertEqual(self.free_tonnes(), 10.0)

    def test_pending_requests_reserve_nothing_until_approval_blocks(self):
        self.assertEqual(self.book(self.depositor_client, quantity="6.00").status_code, 201)
        self.assertEqual(self.book(self.depositor_client, quantity="6.00").status_code, 201)
        first = StorageBooking.objects.order_by("id").first()
        second = StorageBooking.objects.order_by("id").last()
        self.assertEqual(self.act(self.operator_client, first, "approve").status_code, 200)
        response = self.act(self.operator_client, second, "approve")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("6.00 t is already stored", str(response.data))
        second.refresh_from_db()
        self.assertEqual(second.status, StorageBooking.Status.REQUESTED)
        self.assertEqual(self.free_tonnes(), 4.0)

    def test_the_depositor_and_outsiders_cannot_manage_someone_elses_load(self):
        booking = make_booking(self.facility, self.depositor, StorageBooking.Status.REQUESTED)
        response = self.act(self.depositor_client, booking, "approve")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertIn("facility owner", response.data["error"]["message"])
        booking.refresh_from_db()
        self.assertEqual(booking.status, StorageBooking.Status.REQUESTED)
        for verb in ("reject", "check_in", "release"):
            self.assertEqual(self.act(self.depositor_client, booking, verb).status_code, 403, verb)
        stored = make_booking(self.facility, self.depositor, StorageBooking.Status.STORED)
        self.assertEqual(self.act(self.depositor_client, stored, "release").status_code, 403)
        self.assertEqual(self.act(self.stranger_client, stored, "release").status_code, 404)
        stored.refresh_from_db()
        self.assertEqual(stored.status, StorageBooking.Status.STORED)

    def test_illegal_transitions_are_rejected(self):
        requested = make_booking(self.facility, self.depositor, StorageBooking.Status.REQUESTED)
        response = self.act(self.operator_client, requested, "release")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("'requested'", str(response.data))
        self.assertIn("'released'", str(response.data))
        self.assertEqual(self.act(self.operator_client, requested, "check_in").status_code, 400)
        self.assertEqual(self.act(self.operator_client, requested, "approve").status_code, 200)
        self.assertEqual(self.act(self.operator_client, requested, "approve").status_code, 400)
        stored = make_booking(self.facility, self.depositor, StorageBooking.Status.STORED)
        self.assertEqual(self.act(self.operator_client, stored, "approve").status_code, 400)

    def test_happy_path_snapshots_days_and_charges(self):
        created = self.book(self.depositor_client, quantity="2.40")
        booking = StorageBooking.objects.get(pk=created.data["id"])
        self.assertEqual(self.act(self.operator_client, booking, "approve").status_code, 200)
        self.assertEqual(self.act(self.operator_client, booking, "check_in").status_code, 200)
        self.assertEqual(self.act(self.operator_client, booking, "release").status_code, 200)
        booking.refresh_from_db()
        # By hand: released on the deposit day = 1 inclusive day,
        # Rs 12.50/tonne-day x 2.40 t x 1 day = Rs 30.00
        self.assertEqual(booking.status, StorageBooking.Status.RELEASED)
        self.assertEqual(booking.storage_days, 1)
        self.assertEqual(booking.charges, Decimal("30.00"))
        self.assertEqual(booking.actual_release_date, self.today)
        self.assertIsNone(booking.expected_release_date)
        self.assertEqual(Notification.objects.filter(user=self.operator).count(), 1)
        self.assertEqual(Notification.objects.filter(user=self.depositor).count(), 3)
        note = Notification.objects.filter(user=self.depositor).order_by("id").last()
        self.assertIn("2.40 t of Onion was released", note.message)
        self.assertIn("1 storage day(s)", note.message)
        self.assertIn("Rs 30.00", note.message)
        self.assertIn("Rs 12.50 per tonne-day", note.message)

    def test_charges_use_the_real_stored_dates(self):
        stored = make_booking(self.facility, self.depositor, StorageBooking.Status.STORED,
                              quantity="2.00", deposit_date=self.today - timedelta(days=4))
        response = self.act(self.operator_client, stored, "release")
        self.assertEqual(response.status_code, 200, response.data)
        # By hand: 5 inclusive days x 2.00 t x Rs 12.50 = Rs 125.00
        self.assertEqual(response.data["storage_days"], 5)
        self.assertEqual(Decimal(response.data["charges"]), Decimal("125.00"))
        self.assertEqual(response.data["actual_release_date"], self.today.isoformat())

    def test_a_load_released_before_its_deposit_day_is_never_charged_for_zero_days(self):
        future = make_booking(self.facility, self.depositor, StorageBooking.Status.STORED,
                              quantity="2.00", deposit_date=self.today + timedelta(days=3))
        response = self.act(self.operator_client, future, "release")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["storage_days"], 1)
        self.assertEqual(Decimal(response.data["charges"]), Decimal("25.00"))

    def test_platform_admin_can_release_for_the_operator(self):
        stored = make_booking(self.facility, self.depositor, StorageBooking.Status.STORED)
        response = self.act(self.admin_client, stored, "release")
        self.assertEqual(response.status_code, 200, response.data)
        stored.refresh_from_db()
        self.assertEqual(stored.status, StorageBooking.Status.RELEASED)

    def test_depositor_can_cancel_a_request_but_not_a_stored_load(self):
        requested = make_booking(self.facility, self.depositor, StorageBooking.Status.REQUESTED)
        self.assertEqual(self.act(self.operator_client, requested, "cancel").status_code, 403)
        response = self.act(self.depositor_client, requested, "cancel")
        self.assertEqual(response.status_code, 200, response.data)
        requested.refresh_from_db()
        self.assertEqual(requested.status, StorageBooking.Status.CANCELLED)
        self.assertNotIn("space is free again",
                         Notification.objects.get(user=self.operator).message)

        stored = make_booking(self.facility, self.depositor, StorageBooking.Status.STORED)
        self.assertEqual(self.act(self.depositor_client, stored, "cancel").status_code, 400)
        stored.refresh_from_db()
        self.assertEqual(stored.status, StorageBooking.Status.STORED)

    def test_cancelling_an_approved_load_tells_the_owner_the_space_is_free(self):
        approved = make_booking(self.facility, self.depositor, StorageBooking.Status.APPROVED,
                                quantity="4.00")
        self.assertEqual(self.free_tonnes(), 6.0)
        response = self.act(self.depositor_client, approved, "cancel")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.free_tonnes(), 10.0)
        self.assertIn("4.00 t of space is free again (10.00 t of 10.00 t total)",
                      Notification.objects.get(user=self.operator).message)

    def test_reject_then_terminal(self):
        requested = make_booking(self.facility, self.depositor, StorageBooking.Status.REQUESTED)
        response = self.act(self.operator_client, requested, "reject")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(Notification.objects.filter(user=self.depositor).count(), 1)
        self.assertEqual(self.act(self.operator_client, requested, "approve").status_code, 400)
        self.assertEqual(self.act(self.depositor_client, requested, "cancel").status_code, 400)

    def test_booking_filters(self):
        stored = make_booking(self.facility, self.depositor, StorageBooking.Status.STORED)
        other = make_facility(self.operator, name="Second Hall")
        make_booking(other, self.depositor, StorageBooking.Status.REQUESTED)
        response = self.operator_client.get(BOOKINGS, {"status": "stored"})
        self.assertEqual([row["id"] for row in response.data["results"]], [stored.id])
        response = self.operator_client.get(BOOKINGS, {"facility": other.id})
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["facility_name"], "Second Hall")


class WarehouseDashboardTests(TestCase):
    def setUp(self):
        self.operator = User.objects.create_user("godown3", "g3@example.com", "StrongPass!234")
        self.neighbour = User.objects.create_user("godown4", "g4@example.com", "StrongPass!234")
        self.depositor = User.objects.create_user("grower3", "r3@example.com", "StrongPass!234")
        grant_role(self.operator, Role.WAREHOUSE)
        grant_role(self.neighbour, Role.WAREHOUSE)

    def test_fresh_operator_sees_real_zeros(self):
        payload = build_warehouse_dashboard(self.operator, timezone.localdate())
        metrics = metrics_of(payload)
        self.assertEqual(list(metrics), [
            "facilities", "available_facilities", "maintenance_facilities", "requests_waiting",
            "tonnes_stored", "free_capacity", "released_bookings", "storage_revenue",
            "unread_notifications",
        ])
        self.assertEqual([item["label"] for item in payload["metrics"]], [
            "Storage sites", "Open for booking", "Under maintenance",
            "Deposit requests to decide", "Tonnes stored right now", "Free capacity (tonnes)",
            "Loads released", "Charges on released loads", "Unread notifications",
        ])
        for key in ("facilities", "available_facilities", "maintenance_facilities",
                    "requests_waiting", "released_bookings", "unread_notifications"):
            self.assertEqual(metrics[key]["value"], 0, key)
        for key in ("tonnes_stored", "free_capacity", "storage_revenue"):
            self.assertEqual(metrics[key]["value"], 0.0, key)
        self.assertEqual(metrics["requests_waiting"]["hint"], "approve or check them in")
        self.assertEqual(payload["focus"]["pending_deposits"], [])

    def test_aggregates_only_cover_the_callers_own_rows(self):
        roomy = make_facility(self.operator, capacity_tonnes=Decimal("20.00"))
        make_facility(self.operator, name="Small Hall", capacity_tonnes=Decimal("5.00"),
                      status=StorageFacility.Status.MAINTENANCE)
        theirs = make_facility(self.neighbour, name="Their Store",
                               capacity_tonnes=Decimal("100.00"))
        make_booking(roomy, self.depositor, StorageBooking.Status.STORED, quantity="3.00")
        make_booking(roomy, self.depositor, StorageBooking.Status.APPROVED, quantity="2.50")
        StorageBooking.objects.create(
            facility=roomy, depositor=self.depositor, commodity="Potato",
            quantity_tonnes=Decimal("1.00"), deposit_date=TODAY - timedelta(days=8),
            actual_release_date=TODAY, storage_days=8, charges=Decimal("100.00"),
            status=StorageBooking.Status.RELEASED,
        )
        for offset, quantity in ((1, "1.20"), (2, "0.30"), (3, "0.40"),
                                 (4, "0.50"), (5, "0.60"), (6, "0.70")):
            make_booking(roomy, self.depositor, StorageBooking.Status.REQUESTED,
                         quantity=quantity, deposit_date=TODAY + timedelta(days=offset))
        make_booking(theirs, self.depositor, StorageBooking.Status.REQUESTED, quantity="9.00")
        make_booking(theirs, self.depositor, StorageBooking.Status.STORED, quantity="9.00")

        payload = build_warehouse_dashboard(self.operator, TODAY)
        metrics = metrics_of(payload)
        self.assertEqual(metrics["facilities"]["value"], 2)
        self.assertEqual(metrics["available_facilities"]["value"], 1)
        self.assertEqual(metrics["maintenance_facilities"]["value"], 1)
        self.assertEqual(metrics["requests_waiting"]["value"], 6)
        self.assertEqual(metrics["tonnes_stored"]["value"], 5.5)
        self.assertEqual(metrics["free_capacity"]["value"], 19.5)  # 25.00 rated minus 5.50 in
        self.assertEqual(metrics["released_bookings"]["value"], 1)
        self.assertEqual(metrics["storage_revenue"]["value"], 100.0)
        self.assertEqual(metrics["unread_notifications"]["value"],
                         Notification.objects.filter(user=self.operator, is_read=False).count())

        pending = payload["focus"]["pending_deposits"]
        self.assertEqual(len(pending), 5)
        self.assertEqual(set(pending[0]), {"id", "commodity", "depositor", "quantity_tonnes",
                                           "deposit_date", "facility"})
        self.assertEqual([entry["deposit_date"] for entry in pending],
                         sorted(entry["deposit_date"] for entry in pending))
        self.assertEqual(pending[0]["deposit_date"], TODAY + timedelta(days=1))
        self.assertAlmostEqual(pending[0]["quantity_tonnes"], 1.2)
        self.assertEqual(pending[0]["depositor"], "grower3")
        self.assertEqual(pending[0]["commodity"], "Onion")
        self.assertTrue(all(entry["facility"] == "Nasik Cold Store" for entry in pending))
