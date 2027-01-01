from datetime import timedelta
from decimal import Decimal

from accounts.models import Role
from accounts.services import grant_role
from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from equipment.models import (
    Booking,
    Equipment,
    EquipmentReview,
    MaintenanceRecord,
)


def make_equipment(owner, **overrides):
    defaults = dict(
        owner=owner, name="Mahindra 575", category=Equipment.Category.TRACTOR,
        rental_price_per_day=Decimal("1200.00"), location="Nasik", state="Maharashtra",
    )
    defaults.update(overrides)
    return Equipment.objects.create(**defaults)


class EquipmentApiTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("mech", "m@example.com", "StrongPass!234")
        self.renter = User.objects.create_user("farmer", "f@example.com", "StrongPass!234")
        self.stranger = User.objects.create_user("other", "o@example.com", "StrongPass!234")
        grant_role(self.owner, Role.EQUIPMENT)
        self.owner_client = APIClient()
        self.owner_client.force_authenticate(self.owner)
        self.renter_client = APIClient()
        self.renter_client.force_authenticate(self.renter)
        self.stranger_client = APIClient()
        self.stranger_client.force_authenticate(self.stranger)

    def test_public_list_and_retrieve_without_auth(self):
        item = make_equipment(self.owner)
        res = APIClient().get("/api/v1/equipment/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["count"], 1)
        res = APIClient().get(f"/api/v1/equipment/{item.id}/")
        self.assertEqual(res.status_code, 200)

    def test_create_requires_auth(self):
        res = APIClient().post("/api/v1/equipment/", {"name": "Pump", "category": "pump",
                                                      "rental_price_per_day": "300",
                                                      "location": "Pune", "state": "MH"},
                               format="json")
        self.assertEqual(res.status_code, 401)

    def test_listing_machinery_without_the_provider_workspace_is_forbidden(self):
        res = self.renter_client.post("/api/v1/equipment/", {
            "name": "Rotavator", "category": "tractor_implementation",
            "rental_price_per_day": "800.00", "location": "Nasik", "state": "Maharashtra",
        }, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        self.assertIn("Equipment Provider", res.data["error"]["message"])
        self.assertFalse(Equipment.objects.exists())

    def test_owner_create_persists(self):
        res = self.owner_client.post("/api/v1/equipment/", {
            "name": "Sprayer", "category": "sprayer", "rental_price_per_day": "250.00",
            "location": "Pune", "state": "Maharashtra",
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(Equipment.objects.get().owner, self.owner)

    def test_non_owner_cannot_update(self):
        item = make_equipment(self.owner)
        res = self.stranger_client.patch(f"/api/v1/equipment/{item.id}/",
                                         {"rental_price_per_day": "1"}, format="json")
        self.assertIn(res.status_code, (403, 404))
        item.refresh_from_db()
        self.assertEqual(item.rental_price_per_day, Decimal("1200.00"))

    def test_price_validation(self):
        for bad in ("0", "-5"):
            res = self.owner_client.post("/api/v1/equipment/", {
                "name": "Tiller", "category": "power_tiller", "rental_price_per_day": bad,
                "location": "Pune", "state": "Maharashtra",
            }, format="json")
            self.assertEqual(res.status_code, 400, res.data)

    def test_serializer_exposes_upcoming_approved_count_only(self):
        item = make_equipment(self.owner)
        today = timezone.localdate()
        Booking.objects.create(
            equipment=item, renter=self.renter, start_date=today + timedelta(days=2),
            end_date=today + timedelta(days=3), quoted_total=Decimal("2400.00"),
            status=Booking.Status.APPROVED,
        )
        res = APIClient().get(f"/api/v1/equipment/{item.id}/")
        self.assertEqual(res.data["upcoming_approved_bookings"], 1)
        body = str(res.data)
        self.assertNotIn("farmer", body)  # renter identity is not leaked here


class BookingFlowTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("mech2", "m2@example.com", "StrongPass!234")
        self.renter = User.objects.create_user("grower2", "g2@example.com", "StrongPass!234")
        self.owner_client = APIClient()
        self.owner_client.force_authenticate(self.owner)
        self.renter_client = APIClient()
        self.renter_client.force_authenticate(self.renter)
        self.item = make_equipment(self.owner)
        self.today = timezone.localdate()

    def book(self, client, start, end, equipment=None):
        return client.post("/api/v1/equipment/bookings/", {
            "equipment": (equipment or self.item).id,
            "start_date": start.isoformat(), "end_date": end.isoformat(),
            "message": "need for harvest",
        }, format="json")

    def create_booking(self, start, end, status=Booking.Status.REQUESTED):
        return Booking.objects.create(
            equipment=self.item, renter=self.renter, start_date=start, end_date=end,
            quoted_total=Decimal("2400.00"), status=status,
        )

    def test_booking_date_validation(self):
        res = self.book(self.renter_client, self.today + timedelta(days=5),
                        self.today + timedelta(days=2))
        self.assertEqual(res.status_code, 400)  # end < start
        res = self.book(self.renter_client, self.today - timedelta(days=3),
                        self.today - timedelta(days=1))
        self.assertEqual(res.status_code, 400)  # start in the past

    def test_cannot_book_maintenance_equipment(self):
        self.item.status = Equipment.Status.MAINTENANCE
        self.item.save(update_fields=["status"])
        res = self.book(self.renter_client, self.today, self.today + timedelta(days=1))
        self.assertEqual(res.status_code, 400)

    def test_create_snapshots_quoted_total_and_days(self):
        res = self.book(self.renter_client, self.today, self.today + timedelta(days=2))
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["total_days"], 3)
        self.assertEqual(Decimal(res.data["quoted_total"]), Decimal("3600.00"))
        self.assertEqual(res.data["status"], "requested")

    def test_overlapping_requests_do_not_block_until_approval(self):
        d1 = self.book(self.renter_client, self.today + timedelta(days=1),
                       self.today + timedelta(days=2))
        d2 = self.book(self.renter_client, self.today + timedelta(days=1),
                       self.today + timedelta(days=2))
        self.assertEqual(d1.status_code, 201)
        self.assertEqual(d2.status_code, 201)
        # first approval wins, second gets the conflict
        first = self.owner_client.post(f"/api/v1/equipment/bookings/{d1.data['id']}/approve/",
                                       {}, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        second = self.owner_client.post(f"/api/v1/equipment/bookings/{d2.data['id']}/approve/",
                                        {}, format="json")
        self.assertEqual(second.status_code, 400)
        self.assertIn("Conflicting confirmed booking", str(second.data))

    def test_non_overlapping_approvals_allowed(self):
        b1 = self.create_booking(self.today + timedelta(days=1), self.today + timedelta(days=2))
        b2 = self.create_booking(self.today + timedelta(days=3), self.today + timedelta(days=4))
        for b in (b1, b2):
            res = self.owner_client.post(f"/api/v1/equipment/bookings/{b.id}/approve/",
                                         {}, format="json")
            self.assertEqual(res.status_code, 200, res.data)

    def test_only_owner_can_approve(self):
        booking = self.create_booking(self.today, self.today + timedelta(days=1))
        res = self.renter_client.post(f"/api/v1/equipment/bookings/{booking.id}/approve/",
                                      {}, format="json")
        self.assertEqual(res.status_code, 403)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.REQUESTED)

    def test_only_renter_can_cancel(self):
        booking = self.create_booking(self.today, self.today + timedelta(days=1))
        res = self.owner_client.post(f"/api/v1/equipment/bookings/{booking.id}/cancel/",
                                     {}, format="json")
        self.assertEqual(res.status_code, 403)
        res = self.renter_client.post(f"/api/v1/equipment/bookings/{booking.id}/cancel/",
                                      {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)

    def test_status_machine(self):
        booking = self.create_booking(self.today, self.today + timedelta(days=1))
        # complete from requested -> 400
        res = self.owner_client.post(f"/api/v1/equipment/bookings/{booking.id}/complete/",
                                     {}, format="json")
        self.assertEqual(res.status_code, 400)
        # reject then approve -> 400 (terminal)
        res = self.owner_client.post(f"/api/v1/equipment/bookings/{booking.id}/reject/",
                                     {}, format="json")
        self.assertEqual(res.status_code, 200)
        res = self.owner_client.post(f"/api/v1/equipment/bookings/{booking.id}/approve/",
                                     {}, format="json")
        self.assertEqual(res.status_code, 400)
        # approved -> completed works
        b2 = self.create_booking(self.today + timedelta(days=10),
                                 self.today + timedelta(days=11))
        self.owner_client.post(f"/api/v1/equipment/bookings/{b2.id}/approve/", {}, format="json")
        res = self.owner_client.post(f"/api/v1/equipment/bookings/{b2.id}/complete/",
                                     {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        b2.refresh_from_db()
        self.assertEqual(b2.status, Booking.Status.COMPLETED)

    def test_completed_booking_still_blocks_overlap(self):
        self.create_booking(self.today + timedelta(days=1), self.today + timedelta(days=3),
                            status=Booking.Status.COMPLETED)
        new = self.create_booking(self.today + timedelta(days=2), self.today + timedelta(days=4))
        res = self.owner_client.post(f"/api/v1/equipment/bookings/{new.id}/approve/",
                                     {}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("Conflicting confirmed booking", str(res.data))

    def test_list_shows_only_own_side_bookings(self):
        other_renter = User.objects.create_user("third2", "t2@example.com", "StrongPass!234")
        c = APIClient()
        c.force_authenticate(other_renter)
        self.book(self.renter_client, self.today, self.today + timedelta(days=1))
        mine = self.renter_client.get("/api/v1/equipment/bookings/")
        theirs = c.get("/api/v1/equipment/bookings/")
        owner_view = self.owner_client.get("/api/v1/equipment/bookings/")
        self.assertEqual(mine.data["count"], 1)
        self.assertEqual(theirs.data["count"], 0)
        self.assertEqual(owner_view.data["count"], 1)  # as equipment owner


class MaintenanceRecordTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("provider1", "p1@example.com", "StrongPass!234")
        self.other_provider = User.objects.create_user("provider2", "p2@example.com",
                                                       "StrongPass!234")
        self.renter = User.objects.create_user("grower3", "g3@example.com", "StrongPass!234")
        grant_role(self.owner, Role.EQUIPMENT)
        grant_role(self.other_provider, Role.EQUIPMENT)
        self.client = APIClient()
        self.client.force_authenticate(self.owner)
        self.renter_client = APIClient()
        self.renter_client.force_authenticate(self.renter)
        self.item = make_equipment(self.owner)
        self.foreign = make_equipment(self.other_provider, name="Foreign harvester",
                                      category=Equipment.Category.HARVESTER)
        self.today = timezone.localdate()

    def record(self, equipment=None, **overrides):
        payload = {
            "equipment": (equipment or self.item).id,
            "performed_on": self.today.isoformat(),
            "description": "Replaced hydraulic oil",
            "cost": "1200.00",
            "completed": True,
            **overrides,
        }
        return self.client.post("/api/v1/maintenance-records/", payload, format="json")

    def test_owner_records_service_and_equipment_headline_updates(self):
        res = self.record()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["equipment_name"], self.item.name)

        detail = APIClient().get(f"/api/v1/equipment/{self.item.id}/")
        self.assertEqual(str(detail.data["last_maintenance_on"]), self.today.isoformat())

        summary = self.client.get("/api/v1/maintenance-records/summary/")
        self.assertEqual(summary.status_code, 200, summary.data)
        self.assertEqual(summary.data["count"], 1)
        self.assertEqual(summary.data["completed"], 1)
        self.assertEqual(summary.data["planned"], 0)
        self.assertEqual(Decimal(str(summary.data["total_cost"])), Decimal("1200.00"))

    def test_requires_the_provider_workspace(self):
        payload = {
            "equipment": self.item.id, "performed_on": self.today.isoformat(),
            "description": "Tried to log a service",
        }
        res = self.renter_client.post("/api/v1/maintenance-records/", payload, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        self.assertFalse(MaintenanceRecord.objects.exists())

    def test_foreign_machine_rejected_and_lists_stay_scoped(self):
        res = self.record(equipment=self.foreign)
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("equipment", res.data["error"]["errors"])

        foreign_record = MaintenanceRecord.objects.create(
            equipment=self.foreign, performed_on=self.today,
            description="Foreign service entry", cost=Decimal("50.00"),
        )
        own = self.record()
        self.assertEqual(own.status_code, 201, own.data)

        listing = self.client.get("/api/v1/maintenance-records/")
        self.assertEqual(listing.data["count"], 1)
        self.assertEqual(self.client.get(
            f"/api/v1/maintenance-records/{foreign_record.id}/").status_code, 404)
        summary = self.client.get("/api/v1/maintenance-records/summary/")
        self.assertEqual(summary.data["count"], 1)

    def test_summary_separates_planned_and_completed_work(self):
        self.record()
        self.record(performed_on=(self.today + timedelta(days=2)).isoformat(),
                    description="Replace brake pads", cost=None, completed=False)
        summary = self.client.get("/api/v1/maintenance-records/summary/")
        self.assertEqual(summary.data["count"], 2)
        self.assertEqual(summary.data["completed"], 1)
        self.assertEqual(summary.data["planned"], 1)

    def test_description_minimum_and_delete(self):
        short = self.record(description="oil")
        self.assertEqual(short.status_code, 400, short.data)
        created = self.record()
        res = self.client.delete(f"/api/v1/maintenance-records/{created.data['id']}/")
        self.assertEqual(res.status_code, 204)
        self.assertFalse(MaintenanceRecord.objects.exists())

    def test_blank_cost_is_accepted(self):
        res = self.record(cost=None)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertIsNone(res.data["cost"])


class EquipmentAvailabilityTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("provider4", "p4@example.com", "StrongPass!234")
        self.renter = User.objects.create_user("grower4", "g4@example.com", "StrongPass!234")
        self.item = make_equipment(self.owner)
        self.anon = APIClient()
        self.today = timezone.localdate()

    def booking(self, start, end, status=Booking.Status.APPROVED):
        return Booking.objects.create(
            equipment=self.item, renter=self.renter, start_date=start, end_date=end,
            quoted_total=Decimal("2400.00"), status=status,
        )

    def test_public_busy_windows_are_anonymous(self):
        self.booking(self.today + timedelta(days=2), self.today + timedelta(days=4))
        self.booking(self.today + timedelta(days=6), self.today + timedelta(days=7),
                     status=Booking.Status.REQUESTED)
        res = self.anon.get(f"/api/v1/equipment/{self.item.id}/availability/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(len(res.data["booked_windows"]), 1)
        self.assertNotIn("grower4", str(res.data))
        self.assertNotIn("renter", str(res.data))

    def test_window_check_reports_overlap_and_clear_dates(self):
        self.booking(self.today + timedelta(days=2), self.today + timedelta(days=4))
        busy = self.anon.get(
            f"/api/v1/equipment/{self.item.id}/availability/"
            f"?from={(self.today + timedelta(days=3)).isoformat()}"
            f"&to={(self.today + timedelta(days=5)).isoformat()}")
        self.assertEqual(busy.status_code, 200, busy.data)
        self.assertFalse(busy.data["available"])
        self.assertIn("approved booking", busy.data["reason"])

        free = self.anon.get(
            f"/api/v1/equipment/{self.item.id}/availability/"
            f"?from={(self.today + timedelta(days=6)).isoformat()}"
            f"&to={(self.today + timedelta(days=7)).isoformat()}")
        self.assertTrue(free.data["available"])
        self.assertIsNone(free.data["reason"])

    def test_maintenance_and_published_bounds_block_a_window(self):
        self.item.status = Equipment.Status.MAINTENANCE
        self.item.save(update_fields=["status"])
        res = self.anon.get(
            f"/api/v1/equipment/{self.item.id}/availability/"
            f"?from={self.today.isoformat()}&to={self.today.isoformat()}")
        self.assertFalse(res.data["available"])
        self.assertIn("maintenance", res.data["reason"].lower())

        self.item.status = Equipment.Status.AVAILABLE
        self.item.available_from = self.today + timedelta(days=5)
        self.item.available_to = self.today + timedelta(days=10)
        self.item.save(update_fields=["status", "available_from", "available_to"])
        outside = self.anon.get(
            f"/api/v1/equipment/{self.item.id}/availability/"
            f"?from={self.today.isoformat()}&to={(self.today + timedelta(days=2)).isoformat()}")
        self.assertFalse(outside.data["available"])
        self.assertIn("outside", outside.data["reason"].lower())

    def test_requested_bookings_do_not_block_availability(self):
        self.booking(self.today + timedelta(days=1), self.today + timedelta(days=3),
                     status=Booking.Status.REQUESTED)
        res = self.anon.get(
            f"/api/v1/equipment/{self.item.id}/availability/"
            f"?from={(self.today + timedelta(days=1)).isoformat()}"
            f"&to={(self.today + timedelta(days=2)).isoformat()}")
        self.assertTrue(res.data["available"])

    def test_invalid_windows_are_rejected(self):
        url = f"/api/v1/equipment/{self.item.id}/availability/"
        half = self.anon.get(url + f"?from={self.today.isoformat()}")
        self.assertEqual(half.status_code, 400, half.data)
        self.assertEqual(half.data["error"]["code"], "incomplete_window")

        backwards = self.anon.get(
            url + f"?from={(self.today + timedelta(days=2)).isoformat()}"
            f"&to={(self.today + timedelta(days=1)).isoformat()}")
        self.assertEqual(backwards.status_code, 400, backwards.data)
        self.assertEqual(backwards.data["error"]["code"], "invalid_window")

        past = self.anon.get(
            url + f"?from={(self.today - timedelta(days=2)).isoformat()}"
            f"&to={(self.today - timedelta(days=1)).isoformat()}")
        self.assertEqual(past.status_code, 400, past.data)
        self.assertEqual(past.data["error"]["code"], "past_window")

        garbage = self.anon.get(url + "?from=not-a-date&to=also-not")
        self.assertEqual(garbage.status_code, 400, garbage.data)
        self.assertEqual(garbage.data["error"]["code"], "invalid_date")


class EquipmentReviewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("provider5", "p5@example.com", "StrongPass!234")
        self.renter = User.objects.create_user("grower5", "g5@example.com", "StrongPass!234")
        self.stranger = User.objects.create_user("grower6", "g6@example.com", "StrongPass!234")
        self.owner_client = APIClient()
        self.owner_client.force_authenticate(self.owner)
        self.renter_client = APIClient()
        self.renter_client.force_authenticate(self.renter)
        self.stranger_client = APIClient()
        self.stranger_client.force_authenticate(self.stranger)
        self.item = make_equipment(self.owner)
        self.today = timezone.localdate()

    def completed_booking(self, renter=None):
        return Booking.objects.create(
            equipment=self.item, renter=renter or self.renter,
            start_date=self.today - timedelta(days=3),
            end_date=self.today - timedelta(days=2),
            quoted_total=Decimal("2400.00"), status=Booking.Status.COMPLETED,
        )

    def review(self, booking, **overrides):
        payload = {"booking": booking.id, "rating": 5, "comment": "Well maintained",
                   **overrides}
        return self.renter_client.post("/api/v1/equipment-reviews/", payload, format="json")

    def test_renter_reviews_a_completed_booking(self):
        booking = self.completed_booking()
        res = self.review(booking)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["equipment"], self.item.id)
        self.assertEqual(res.data["equipment_name"], self.item.name)
        self.assertEqual(res.data["renter_username"], "grower5")
        review = EquipmentReview.objects.get()
        self.assertEqual(review.owner, self.owner)
        self.assertEqual(review.renter, self.renter)

        detail = APIClient().get(f"/api/v1/equipment/{self.item.id}/")
        self.assertEqual(detail.data["rating_average"], 5.0)
        self.assertEqual(detail.data["review_count"], 1)

    def test_requires_own_completed_booking_once(self):
        requested = Booking.objects.create(
            equipment=self.item, renter=self.renter, start_date=self.today,
            end_date=self.today + timedelta(days=1), quoted_total=Decimal("2400.00"),
            status=Booking.Status.REQUESTED,
        )
        self.assertEqual(self.review(requested).status_code, 400)

        mine = self.completed_booking()
        theirs = self.completed_booking(renter=self.stranger)
        foreign = self.review(theirs)
        self.assertEqual(foreign.status_code, 400, foreign.data)
        self.assertIn("booking", foreign.data["error"]["errors"])

        first = self.review(mine)
        self.assertEqual(first.status_code, 201, first.data)
        duplicate = self.review(mine)
        self.assertEqual(duplicate.status_code, 400, duplicate.data)
        self.assertIn("already", str(duplicate.data).lower())

    def test_rating_must_be_between_one_and_five(self):
        for rating in (0, 6):
            booking = self.completed_booking()
            res = self.review(booking, rating=rating)
            self.assertEqual(res.status_code, 400, res.data)
        self.assertFalse(EquipmentReview.objects.exists())

    def test_provider_reply_owner_only(self):
        booking = self.completed_booking()
        review = self.review(booking).data
        url = f"/api/v1/equipment-reviews/{review['id']}/reply/"

        foreign = self.renter_client.post(url, {"reply": "Thanks"}, format="json")
        self.assertEqual(foreign.status_code, 403, foreign.data)
        self.assertEqual(foreign.data["error"]["code"], "not_your_review")

        empty = self.owner_client.post(url, {"reply": "  "}, format="json")
        self.assertEqual(empty.status_code, 400, empty.data)
        self.assertEqual(empty.data["error"]["code"], "reply_required")

        reply = self.owner_client.post(url, {"reply": "Thank you - see you next season."},
                                       format="json")
        self.assertEqual(reply.status_code, 200, reply.data)
        self.assertEqual(reply.data["provider_reply"], "Thank you - see you next season.")

    def test_owner_and_renter_filters(self):
        first = self.completed_booking()
        second = self.completed_booking(renter=self.stranger)
        self.review(first)
        self.stranger_client.post("/api/v1/equipment-reviews/", {
            "booking": second.id, "rating": 4, "comment": "Solid machine",
        }, format="json")

        mine = self.renter_client.get("/api/v1/equipment-reviews/?role=renter")
        self.assertEqual(mine.data["count"], 1)
        self.assertEqual(mine.data["results"][0]["renter_username"], "grower5")

        owner_view = self.owner_client.get("/api/v1/equipment-reviews/?mine=1")
        self.assertEqual(owner_view.data["count"], 2)
        self.assertEqual(self.owner_client.get(
            "/api/v1/equipment-reviews/?equipment=" + str(self.item.id)).data["count"], 2)
