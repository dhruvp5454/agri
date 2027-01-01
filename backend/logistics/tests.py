"""Transport & logistics tests.

Coverage is deliberate about three things the owner cares most about: permissions are
enforced in Django (403/404, never a client-side assumption), quoted numbers come from
the vehicle's own stored tariff, and dashboard values are live aggregates.
"""
from decimal import Decimal
from datetime import timedelta
from itertools import count

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.test import APIClient

from accounts.models import Role
from accounts.services import grant_role, revoke_role
from logistics import services
from logistics.dashboard import build
from logistics.models import TransportRequest, Vehicle
from notifications.models import Notification

_REGISTRATIONS = count(1)


def make_vehicle(owner, **overrides):
    defaults = dict(
        owner=owner, name="Eicher Pro 2049",
        registration_no=f"MH12AB{next(_REGISTRATIONS):04d}",
        category=Vehicle.Category.LCV, capacity_tonnes=Decimal("5.00"),
        rate_per_km=Decimal("28.50"), base_per_trip=Decimal("500.00"),
        home_location="Nasik", home_state="Maharashtra",
    )
    defaults.update(overrides)
    return Vehicle.objects.create(**defaults)


def make_trip(requester, vehicle, **overrides):
    """A stored trip, built directly so dashboard maths is not diluted by notifications."""
    defaults = dict(
        requester=requester, vehicle=vehicle, cargo="Onion",
        quantity_tonnes=Decimal("2.50"), pickup_location="Nasik", drop_location="Pune",
        distance_km=Decimal("200.00"), quoted_cost=Decimal("1000.00"),
        pickup_date=timezone.localdate() + timedelta(days=1),
        status=TransportRequest.Status.REQUESTED,
    )
    defaults.update(overrides)
    return TransportRequest.objects.create(**defaults)


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


class VehicleApiTests(TestCase):
    def setUp(self):
        cache.clear()  # keep DRF throttle counters out of the way between tests
        self.transporter = User.objects.create_user("carrier", "c@example.com",
                                                    "StrongPass!234")
        self.farmer = User.objects.create_user("grower", "g@example.com", "StrongPass!234")
        self.peer = User.objects.create_user("othercarrier", "p@example.com",
                                             "StrongPass!234")
        grant_role(self.transporter, Role.TRANSPORTER)
        grant_role(self.peer, Role.TRANSPORTER)
        self.transporter_client = client_for(self.transporter)
        self.farmer_client = client_for(self.farmer)
        self.peer_client = client_for(self.peer)

    def post_vehicle(self, client, **overrides):
        payload = {
            "name": "Tata 407", "registration_no": f"MH14CD{next(_REGISTRATIONS):04d}",
            "category": "pickup", "capacity_tonnes": "1.50", "rate_per_km": "18.00",
            "home_location": "Pune", "home_state": "Maharashtra",
        }
        payload.update(overrides)
        return client.post("/api/v1/transport/vehicles/", payload, format="json")

    def test_public_list_and_retrieve_without_auth(self):
        vehicle = make_vehicle(self.transporter)
        res = APIClient().get("/api/v1/transport/vehicles/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["count"], 1)
        res = APIClient().get(f"/api/v1/transport/vehicles/{vehicle.id}/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["registration_no"], vehicle.registration_no)

    def test_create_requires_auth(self):
        res = APIClient().post("/api/v1/transport/vehicles/", {"name": "Truck"}, format="json")
        self.assertEqual(res.status_code, 401)

    def test_listing_a_vehicle_without_the_transporter_workspace_is_forbidden(self):
        res = self.post_vehicle(self.farmer_client)
        self.assertEqual(res.status_code, 403, res.data)
        self.assertIn("Transporter", res.data["error"]["message"])
        self.assertFalse(Vehicle.objects.filter(owner=self.farmer).exists())

    def test_transporter_create_persists_and_is_their_own(self):
        res = self.post_vehicle(self.transporter_client)
        self.assertEqual(res.status_code, 201, res.data)
        vehicle = Vehicle.objects.get(pk=res.data["id"])
        self.assertEqual(vehicle.owner, self.transporter)
        self.assertEqual(vehicle.status, Vehicle.Status.AVAILABLE)
        mine = self.transporter_client.get("/api/v1/transport/vehicles/?mine=1")
        self.assertEqual(mine.data["count"], 1)

    def test_mine_filter_excludes_other_transporters(self):
        make_vehicle(self.peer, home_state="Gujarat")
        mine = self.transporter_client.get("/api/v1/transport/vehicles/?mine=1")
        self.assertEqual(mine.data["count"], 0)
        everything = self.transporter_client.get("/api/v1/transport/vehicles/")
        self.assertEqual(everything.data["count"], 1)

    def test_catalogue_filters(self):
        make_vehicle(self.transporter, category=Vehicle.Category.REEFER,
                     status=Vehicle.Status.MAINTENANCE, home_state="Gujarat")
        make_vehicle(self.peer, category=Vehicle.Category.HV, name="Ashok Leyland")
        by_state = APIClient().get("/api/v1/transport/vehicles/?state=gujarat")
        self.assertEqual(by_state.data["count"], 1)
        by_status = APIClient().get("/api/v1/transport/vehicles/?status=maintenance")
        self.assertEqual(by_status.data["count"], 1)
        by_category = APIClient().get("/api/v1/transport/vehicles/?category=hv")
        self.assertEqual(by_category.data["count"], 1)
        by_search = APIClient().get("/api/v1/transport/vehicles/?search=leyland")
        self.assertEqual(by_search.data["count"], 1)
        by_reg = APIClient().get("/api/v1/transport/vehicles/?search=MH1")
        self.assertEqual(by_reg.data["count"], 2)

    def test_duplicate_registration_is_rejected(self):
        vehicle = make_vehicle(self.transporter)
        res = self.post_vehicle(self.transporter_client,
                                registration_no=vehicle.registration_no)
        self.assertEqual(res.status_code, 400, res.data)

    def test_tariff_and_capacity_validation(self):
        for bad_capacity, bad_rate in (("0", "18.00"), ("1.50", "-1")):
            res = self.post_vehicle(self.transporter_client, capacity_tonnes=bad_capacity,
                                    rate_per_km=bad_rate)
            self.assertEqual(res.status_code, 400, res.data)

    def test_non_owner_cannot_change_or_delete_a_vehicle(self):
        vehicle = make_vehicle(self.transporter)
        res = self.peer_client.patch(f"/api/v1/transport/vehicles/{vehicle.id}/",
                                     {"rate_per_km": "1.00"}, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        res = self.peer_client.delete(f"/api/v1/transport/vehicles/{vehicle.id}/")
        self.assertEqual(res.status_code, 403, res.data)
        vehicle.refresh_from_db()
        self.assertEqual(vehicle.rate_per_km, Decimal("28.50"))

    def test_owner_can_put_the_vehicle_into_maintenance(self):
        vehicle = make_vehicle(self.transporter)
        res = self.transporter_client.patch(f"/api/v1/transport/vehicles/{vehicle.id}/",
                                            {"status": "maintenance"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        vehicle.refresh_from_db()
        self.assertEqual(vehicle.status, Vehicle.Status.MAINTENANCE)

    def test_serializer_exposes_open_request_count_only(self):
        vehicle = make_vehicle(self.transporter)
        make_trip(self.farmer, vehicle)
        res = APIClient().get("/api/v1/transport/vehicles/")
        self.assertEqual(res.data["results"][0]["open_requests"], 1)
        self.assertNotIn("grower", str(res.data))  # requester identity is not leaked here


class TransportRequestApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user("mech", "m@example.com", "StrongPass!234")
        self.requester = User.objects.create_user("farmer", "f@example.com",
                                                  "StrongPass!234")
        self.stranger = User.objects.create_user("nobody", "n@example.com",
                                                 "StrongPass!234")
        self.peer_user = User.objects.create_user("rival", "rv@example.com", "StrongPass!234")
        grant_role(self.owner, Role.TRANSPORTER)
        grant_role(self.peer_user, Role.TRANSPORTER)
        self.owner_client = client_for(self.owner)
        self.requester_client = client_for(self.requester)
        self.stranger_client = client_for(self.stranger)
        self.peer_client = client_for(self.peer_user)
        self.vehicle = make_vehicle(self.owner)
        self.today = timezone.localdate()

    def book(self, client=None, **overrides):
        payload = {
            "vehicle": self.vehicle.id, "cargo": "Tomato", "quantity_tonnes": "3.00",
            "pickup_location": "Nasik APMC", "drop_location": "Mumbai",
            "distance_km": "160.00", "pickup_date": (self.today + timedelta(days=1)).isoformat(),
            "message": "needs a covered truck",
        }
        payload.update(overrides)
        return (client or self.requester_client).post("/api/v1/transport/requests/",
                                                      payload, format="json")

    def test_create_computes_quoted_cost_from_the_vehicles_real_tariff(self):
        res = self.book()
        self.assertEqual(res.status_code, 201, res.data)
        # base 500.00 + 28.50/km x 160.00 km = 500.00 + 4560.00
        self.assertEqual(Decimal(res.data["quoted_cost"]), Decimal("5060.00"))
        self.assertEqual(res.data["status"], "requested")
        self.assertEqual(res.data["status_display"], "Requested")
        self.assertEqual(res.data["vehicle_registration"], self.vehicle.registration_no)
        self.assertEqual(res.data["owner_username"], self.owner.username)
        self.assertEqual(res.data["requester_username"], self.requester.username)
        trip = TransportRequest.objects.get(pk=res.data["id"])
        self.assertEqual(trip.requester, self.requester)
        self.assertEqual(trip.distance_km, Decimal("160.00"))

    def test_create_without_a_distance_holds_only_the_fixed_trip_charge(self):
        res = self.requester_client.post("/api/v1/transport/requests/", {
            "vehicle": self.vehicle.id, "cargo": "Cotton", "quantity_tonnes": "1.00",
            "pickup_location": "Yavatmal", "drop_location": "Nagpur",
            "pickup_date": (self.today + timedelta(days=1)).isoformat(),
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertIsNone(res.data["distance_km"])
        self.assertEqual(Decimal(res.data["quoted_cost"]), self.vehicle.base_per_trip)

    def test_over_capacity_booking_is_rejected_quoting_both_numbers(self):
        res = self.book(quantity_tonnes="8.50")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("8.50", str(res.data))
        self.assertIn("5.00", str(res.data))
        self.assertFalse(TransportRequest.objects.exists())

    def test_date_validation(self):
        res = self.book(pickup_date=(self.today - timedelta(days=1)).isoformat())
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("today or later", str(res.data))
        res = self.book(delivery_by=self.today.isoformat(),
                        pickup_date=(self.today + timedelta(days=3)).isoformat())
        self.assertEqual(res.status_code, 400, res.data)

    def test_maintenance_vehicle_cannot_be_booked(self):
        self.vehicle.status = Vehicle.Status.MAINTENANCE
        self.vehicle.save(update_fields=["status"])
        res = self.book()
        self.assertEqual(res.status_code, 400, res.data)

    def test_missing_vehicle_is_rejected(self):
        res = self.book(vehicle=999999)
        self.assertEqual(res.status_code, 400, res.data)

    def test_only_the_requesters_own_farm_can_be_linked(self):
        from farms.models import Farm

        mine = Farm.objects.create(owner=self.requester, name="Home plot",
                                   location="Nasik", state="Maharashtra",
                                   area=Decimal("2.000"), soil_type=Farm.SoilType.LOAMY)
        theirs = Farm.objects.create(owner=self.owner, name="Carriers field",
                                     location="Pune", state="Maharashtra",
                                     area=Decimal("3.000"), soil_type=Farm.SoilType.BLACK)
        res = self.book(farm=theirs.id)
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("your own farms", str(res.data))
        res = self.book(farm=mine.id)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["farm"], mine.id)

    def test_a_transporter_without_other_workspaces_can_book_a_peers_truck(self):
        peer = User.objects.create_user("peeronly", "po@example.com", "StrongPass!234")
        grant_role(peer, Role.TRANSPORTER)
        revoke_role(peer, Role.FARMER)
        res = self.book(client=client_for(peer))
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["requester_username"], "peeronly")

    def test_a_buyer_can_book_a_trip(self):
        buyer = User.objects.create_user("buyer1", "b1@example.com", "StrongPass!234")
        revoke_role(buyer, Role.FARMER)
        grant_role(buyer, Role.BUYER)
        res = self.book(client=client_for(buyer))
        self.assertEqual(res.status_code, 201, res.data)

    def test_an_account_with_no_relevant_workspace_cannot_book(self):
        provider = User.objects.create_user("provisioner", "pv@example.com",
                                            "StrongPass!234")
        revoke_role(provider, Role.FARMER)
        grant_role(provider, Role.EQUIPMENT)
        res = self.book(client=client_for(provider))
        self.assertEqual(res.status_code, 403, res.data)
        self.assertIn("Transport", res.data["error"]["message"])

    def test_anonymous_cannot_book(self):
        self.assertEqual(APIClient().post("/api/v1/transport/requests/",
                                          {"vehicle": self.vehicle.id},
                                          format="json").status_code, 401)

    def test_outsider_cannot_accept_and_the_requester_may_not_accept_its_own(self):
        trip = make_trip(self.requester, self.vehicle)
        res = self.requester_client.post(f"/api/v1/transport/requests/{trip.id}/accept/",
                                         {}, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        self.assertIn("vehicle owner", res.data["error"]["message"])
        trip.refresh_from_db()
        self.assertEqual(trip.status, TransportRequest.Status.REQUESTED)
        # the service refuses the same move even if a row were ever handed to it directly
        with self.assertRaises(PermissionDenied):
            services.accept_request(trip.id, self.stranger)
        # ... and through the API the stranger cannot even see the row
        res = self.stranger_client.post(f"/api/v1/transport/requests/{trip.id}/accept/",
                                        {}, format="json")
        self.assertEqual(res.status_code, 404, res.data)
        trip.refresh_from_db()
        self.assertEqual(trip.status, TransportRequest.Status.REQUESTED)

    def test_illegal_transition_is_a_400(self):
        trip = make_trip(self.requester, self.vehicle)
        res = self.owner_client.post(f"/api/v1/transport/requests/{trip.id}/deliver/",
                                     {}, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("'requested'", str(res.data))
        trip.refresh_from_db()
        self.assertEqual(trip.status, TransportRequest.Status.REQUESTED)

    def test_happy_path_walks_the_graph_and_notifies_both_sides(self):
        res = self.book()
        self.assertEqual(res.status_code, 201, res.data)
        trip_id = res.data["id"]
        self.assertEqual(Notification.objects.filter(user=self.owner).count(), 1)
        self.assertEqual(Notification.objects.filter(user=self.requester).count(), 0)
        for step in ("accept", "start", "deliver"):
            res = self.owner_client.post(f"/api/v1/transport/requests/{trip_id}/{step}/",
                                         {}, format="json")
            self.assertEqual(res.status_code, 200, res.data)
        trip = TransportRequest.objects.get(pk=trip_id)
        self.assertEqual(trip.status, TransportRequest.Status.DELIVERED)
        self.assertEqual(Notification.objects.filter(user=self.requester,
                                                     category="booking").count(), 3)
        latest = Notification.objects.filter(user=self.requester).order_by("-created_at")[0]
        self.assertIn("delivered", latest.title)
        # a delivered trip is terminal
        res = self.owner_client.post(f"/api/v1/transport/requests/{trip_id}/start/",
                                     {}, format="json")
        self.assertEqual(res.status_code, 400, res.data)

    def test_cancel_follows_the_requester_and_the_status_graph(self):
        trip = make_trip(self.requester, self.vehicle)
        res = self.owner_client.post(f"/api/v1/transport/requests/{trip.id}/cancel/",
                                     {}, format="json")
        self.assertEqual(res.status_code, 403, res.data)
        res = self.requester_client.post(f"/api/v1/transport/requests/{trip.id}/cancel/",
                                         {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        trip.refresh_from_db()
        self.assertEqual(trip.status, TransportRequest.Status.CANCELLED)

        departed = make_trip(self.requester, self.vehicle, status=TransportRequest.Status.IN_TRANSIT)
        res = self.requester_client.post(f"/api/v1/transport/requests/{departed.id}/cancel/",
                                         {}, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        departed.refresh_from_db()
        self.assertEqual(departed.status, TransportRequest.Status.IN_TRANSIT)

    def test_reject_from_accepted_is_refused(self):
        trip = make_trip(self.requester, self.vehicle, status=TransportRequest.Status.ACCEPTED)
        res = self.owner_client.post(f"/api/v1/transport/requests/{trip.id}/reject/",
                                     {}, format="json")
        self.assertEqual(res.status_code, 400, res.data)

    def test_platform_admin_may_decide_a_trip_and_sees_every_side(self):
        admin = User.objects.create_user("admin", "a@example.com", "StrongPass!234")
        grant_role(admin, Role.ADMIN)
        trip = make_trip(self.requester, self.vehicle)
        res = client_for(admin).post(f"/api/v1/transport/requests/{trip.id}/accept/",
                                     {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        listing = client_for(admin).get("/api/v1/transport/requests/")
        self.assertEqual(listing.data["count"], 1)

    def test_reads_are_restricted_to_the_parties_on_the_row(self):
        mine = make_trip(self.requester, self.vehicle)
        theirs = make_trip(self.stranger, make_vehicle(self.peer_user))
        passerby = User.objects.create_user("passerby", "pb@example.com", "StrongPass!234")
        as_requester = self.requester_client.get("/api/v1/transport/requests/")
        self.assertEqual([row["id"] for row in as_requester.data["results"]], [mine.id])
        as_owner = self.owner_client.get("/api/v1/transport/requests/")
        self.assertEqual([row["id"] for row in as_owner.data["results"]], [mine.id])
        # a user who is on no row at all gets an empty list, not somebody else's trips
        self.assertEqual(client_for(passerby).get("/api/v1/transport/requests/").data["count"], 0)
        only_their_own = self.stranger_client.get("/api/v1/transport/requests/")
        self.assertEqual([row["id"] for row in only_their_own.data["results"]], [theirs.id])
        res = self.peer_client.get(f"/api/v1/transport/requests/{mine.id}/")
        self.assertEqual(res.status_code, 404, res.data)

    def test_status_and_vehicle_filters(self):
        make_trip(self.requester, self.vehicle, status=TransportRequest.Status.DELIVERED)
        make_trip(self.requester, self.vehicle)
        url = "/api/v1/transport/requests/"
        self.assertEqual(self.requester_client.get(url + "?status=requested").data["count"], 1)
        self.assertEqual(self.requester_client.get(url + "?status=delivered").data["count"], 1)
        self.assertEqual(self.requester_client.get(url + "?status=cancelled").data["count"], 0)
        self.assertEqual(
            self.requester_client.get(url + f"?vehicle={self.vehicle.id}").data["count"], 2)
        self.assertEqual(self.requester_client.get(url + "?vehicle=999999").data["count"], 0)


class TransportServicesTests(TestCase):
    """The rules the views lean on, asserted at the service layer too."""

    def setUp(self):
        self.owner = User.objects.create_user("carrier2", "c2@example.com", "StrongPass!234")
        self.requester = User.objects.create_user("grower2", "g2@example.com",
                                                  "StrongPass!234")
        self.stranger = User.objects.create_user("third2", "t2@example.com",
                                                 "StrongPass!234")
        self.vehicle = make_vehicle(self.owner)
        self.today = timezone.localdate()

    def create(self, **overrides):
        kwargs = dict(requester=self.requester, vehicle_id=self.vehicle.pk, cargo="Soybean",
                      quantity_tonnes=Decimal("4.00"), pickup_location="Indore",
                      drop_location="Nagpur", pickup_date=self.today + timedelta(days=2))
        kwargs.update(overrides)
        return services.create_request(**kwargs)

    def test_quote_snapshot_uses_the_stored_tariff(self):
        trip = self.create(distance_km=Decimal("100.00"))
        self.assertEqual(trip.quoted_cost, Decimal("3350.00"))
        self.assertEqual(TransportRequest.objects.get(pk=trip.pk).quoted_cost, trip.quoted_cost)

    def test_service_rejects_the_same_inputs_the_api_does(self):
        for kwargs, fragment in (
            (dict(vehicle_id=0), "not found"),
            (dict(quantity_tonnes=Decimal("9.00")), "9.00"),
            (dict(pickup_date=self.today - timedelta(days=1)), "today or later"),
            (dict(pickup_date=self.today + timedelta(days=1), delivery_by=self.today),
             "before pickup"),
        ):
            with self.assertRaises(ValidationError) as caught:
                self.create(**kwargs)
            self.assertIn(fragment, str(caught.exception))
        self.assertFalse(TransportRequest.objects.exists())

    def test_transition_table_matches_the_documented_graph(self):
        self.assertEqual(services.TRANSITIONS[TransportRequest.Status.REQUESTED],
                         {TransportRequest.Status.ACCEPTED, TransportRequest.Status.REJECTED,
                          TransportRequest.Status.CANCELLED})
        self.assertEqual(services.TRANSITIONS[TransportRequest.Status.IN_TRANSIT],
                         {TransportRequest.Status.DELIVERED})
        for terminal in (TransportRequest.Status.DELIVERED, TransportRequest.Status.CANCELLED,
                         TransportRequest.Status.REJECTED):
            self.assertEqual(services.TRANSITIONS[terminal], set())

    def test_transitions_notify_the_other_side_with_the_real_status(self):
        trip = self.create()
        for func, expected in ((services.accept_request, "accepted"),
                               (services.start_trip, "in_transit"),
                               (services.deliver_trip, "delivered")):
            moved = func(trip.pk, self.owner)
            self.assertEqual(moved.status, expected)
            note = Notification.objects.filter(user=self.requester).order_by("-created_at")[0]
            self.assertIn(expected, note.title)
        with self.assertRaises(PermissionDenied):
            services.accept_request(trip.pk, self.stranger)


class TransporterDashboardTests(TestCase):
    def setUp(self):
        self.carrier = User.objects.create_user("fleet", "fl@example.com", "StrongPass!234")
        self.requester = User.objects.create_user("sower", "sw@example.com", "StrongPass!234")
        grant_role(self.carrier, Role.TRANSPORTER)
        self.today = timezone.localdate()

    def test_empty_account_reports_zeros_and_an_empty_focus_list(self):
        payload = build(self.carrier, self.today)
        self.assertEqual([m["key"] for m in payload["metrics"]], [
            "vehicles", "available_vehicles", "maintenance_vehicles", "requests_waiting",
            "active_trips", "delivered_trips", "freight_value", "committed_tonnes",
            "unread_notifications",
        ])
        for entry in payload["metrics"]:
            self.assertEqual(entry["value"], 0, entry)
        self.assertEqual(payload["focus"]["requests_waiting"], [])

    def test_labels_are_the_workspace_copy_the_dashboard_renders(self):
        payload = build(self.carrier, self.today)
        self.assertEqual(
            {m["key"]: m["label"] for m in payload["metrics"]},
            {"vehicles": "Vehicles on rent", "available_vehicles": "Available today",
             "maintenance_vehicles": "Under maintenance",
             "requests_waiting": "Requests to decide", "active_trips": "Trips on the road",
             "delivered_trips": "Trips delivered",
             "freight_value": "Quoted value of delivered trips",
             "committed_tonnes": "Tonnes on open trips",
             "unread_notifications": "Unread notifications"},
        )

    def test_metrics_are_live_aggregates_over_the_owners_rows(self):
        truck = make_vehicle(self.carrier)
        reefer = make_vehicle(self.carrier, name="Reefer 9", category=Vehicle.Category.REEFER,
                              status=Vehicle.Status.MAINTENANCE)
        # trips on somebody else's vehicles must not reach my numbers
        make_trip(self.requester, make_vehicle(self.requester, capacity_tonnes=Decimal("9.00")))
        make_trip(self.requester, truck, status=TransportRequest.Status.REQUESTED,
                  quoted_cost=Decimal("1500.00"), quantity_tonnes=Decimal("4.00"))
        make_trip(self.requester, truck, status=TransportRequest.Status.ACCEPTED,
                  quoted_cost=Decimal("2000.00"), quantity_tonnes=Decimal("2.50"))
        make_trip(self.requester, reefer, status=TransportRequest.Status.IN_TRANSIT,
                  quoted_cost=Decimal("900.00"), quantity_tonnes=Decimal("1.50"))
        make_trip(self.requester, truck, status=TransportRequest.Status.DELIVERED,
                  quoted_cost=Decimal("1200.50"), quantity_tonnes=Decimal("3.00"))
        make_trip(self.requester, truck, status=TransportRequest.Status.CANCELLED,
                  quoted_cost=Decimal("700.00"))

        values = {m["key"]: m["value"] for m in build(self.carrier, self.today)["metrics"]}
        self.assertEqual(values["vehicles"], 2)
        self.assertEqual(values["available_vehicles"], 1)
        self.assertEqual(values["maintenance_vehicles"], 1)
        self.assertEqual(values["requests_waiting"], 1)
        self.assertEqual(values["active_trips"], 2)
        self.assertEqual(values["delivered_trips"], 1)
        self.assertEqual(values["freight_value"], 1200.50)
        self.assertEqual(values["committed_tonnes"], 4.00)  # 2.50 accepted + 1.50 rolling
        self.assertEqual(values["unread_notifications"], 0)

    def test_unread_notifications_are_counted_for_this_user_only(self):
        truck = make_vehicle(self.carrier)
        services.create_request(
            requester=self.requester, vehicle_id=truck.pk, cargo="Potato",
            quantity_tonnes=Decimal("2.00"), pickup_location="A", drop_location="B",
            pickup_date=self.today + timedelta(days=1),
        )
        Notification.objects.create(user=self.requester, title="Something else")
        values = {m["key"]: m["value"] for m in build(self.carrier, self.today)["metrics"]}
        self.assertEqual(values["unread_notifications"], 1)
        self.assertEqual(values["requests_waiting"], 1)

    def test_focus_lists_the_five_nearest_open_requests_only(self):
        truck = make_vehicle(self.carrier)
        for offset in range(7):
            make_trip(self.requester, truck,
                      pickup_date=self.today + timedelta(days=offset),
                      cargo=f"Load {offset}")
        focus = build(self.carrier, self.today)["focus"]["requests_waiting"]
        self.assertEqual(len(focus), 5)
        self.assertEqual([row["cargo"] for row in focus],
                         [f"Load {offset}" for offset in range(5)])
        first = focus[0]
        self.assertEqual(set(first), {"id", "cargo", "requester", "vehicle", "pickup_location",
                                      "drop_location", "pickup_date", "quantity_tonnes",
                                      "quoted_cost"})
        self.assertEqual(first["requester"], "sower")
        self.assertEqual(first["vehicle"], "Eicher Pro 2049")
        self.assertEqual(first["pickup_date"], self.today)
        self.assertEqual(first["quantity_tonnes"], 2.50)
        self.assertEqual(first["quoted_cost"], 1000.00)

    def test_builder_is_registered_for_the_transporter_workspace(self):
        from dashboards.registry import BUILDERS
        from dashboards.services import build_dashboard

        self.assertIs(BUILDERS.get(Role.TRANSPORTER), build)
        payload = build_dashboard(self.carrier, Role.TRANSPORTER)
        self.assertEqual(payload["role"], Role.TRANSPORTER)
        self.assertEqual(payload["source"], "this installation's SQLite database")
