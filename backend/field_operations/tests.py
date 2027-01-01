"""Field officer workspace tests.

What these are really about:
* Django, not React, decides access - a stranger's visit id is a 404, a farmer's write is a
  403, and only the officer named on the row can start, complete or re-book it;
* a status only moves along the declared graph, so a scheduled visit cannot be completed
  without being started and a finished row is finished for everybody, administrators
  included;
* input that should never reach the database is refused by the server - past dates, another
  farmer's farm, an empty outcome, a reading dated tomorrow, a farmer booking their own
  visit;
* every dashboard number is this installation's own rows, so a freshly granted officer reads
  real zeros and the focus card holds real visits and real overdue tasks.
"""
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role, UserRole
from accounts.services import grant_role, switch_workspace
from core.factories import auth_client, make_user
from farms.models import Farm
from field_operations import services
from field_operations.dashboard import build
from field_operations.models import CropObservation, FieldVisit, FollowUpTask
from notifications.models import Notification

VISITS = "/api/v1/field/visits/"
OBSERVATIONS = "/api/v1/field/observations/"
FOLLOW_UPS = "/api/v1/field/follow-ups/"
TODAY = timezone.localdate()
FUTURE = TODAY + timedelta(days=3)
PAST = TODAY - timedelta(days=4)


def make_officer(username, **overrides):
    user = make_user(username, **overrides)
    grant_role(user, Role.FIELD_OFFICER)
    return user


def make_farm(owner, **overrides):
    defaults = dict(owner=owner, name="North Field", location="Shivpuri Road",
                    village="Kadane", district="Ratnagiri", state="Maharashtra",
                    area=Decimal("2.500"), area_unit=Farm.AreaUnit.ACRE)
    defaults.update(overrides)
    return Farm.objects.create(**defaults)


def client_for(user):
    api = APIClient()
    api.force_authenticate(user)
    return api


def metrics_of(payload):
    return {item["key"]: item for item in payload["metrics"]}


def message_at(response, field):
    """Read one field's rejection text. Services raise {field: message} like the neighbouring
    apps do; DRF's own serializer errors arrive as {field: [message]} - both are the same
    sentence to a farmer, so the tests read whichever shape came back."""
    value = response.data["error"]["errors"].get(field)
    if isinstance(value, (list, tuple)):
        return " ".join(str(item) for item in value)
    return "" if value is None else str(value)


def book(officer, farmer, **overrides):
    """A real row through the service layer, so no test writes a guarded column by hand."""
    defaults = dict(farm=None, village="Kadane", purpose="Pest survey",
                    scheduled_date=FUTURE)
    defaults.update(overrides)
    return services.create_visit(officer=officer, farmer=farmer, **defaults)


def record(recorded_by, farm, **overrides):
    defaults = dict(crop="Sugarcane",
                    observation_type=CropObservation.ObservationType.PEST,
                    severity=CropObservation.Severity.MEDIUM, visit=None, notes="",
                    observed_on=TODAY, follow_up_required=False)
    defaults.update(overrides)
    return services.create_observation(recorded_by=recorded_by, farm=farm, **defaults)


def raise_task(creator, farmer, **overrides):
    defaults = dict(title="Spray the north plot", due_date=FUTURE, farm=None,
                    observation=None, description="")
    defaults.update(overrides)
    return services.create_follow_up(creator=creator, farmer=farmer, **defaults)


class VisitApiTests(TestCase):
    def setUp(self):
        self.officer = make_officer("officer_ava")
        self.other_officer = make_officer("officer_noor")
        self.farmer = make_user("grower_ramesh", email="r@example.com")
        self.rival = make_user("grower_suresh", email="s@example.com")
        self.buyer = make_user("trader_laxmi", email="t@example.com")
        grant_role(self.buyer, Role.BUYER)
        self.admin = make_user("root_field", email="rf@example.com", is_staff=True)
        self.farm = make_farm(self.farmer)
        self.rival_farm = make_farm(self.rival, name="South Field")
        self.officer_client = client_for(self.officer)
        self.other_client = client_for(self.other_officer)
        self.farmer_client = client_for(self.farmer)
        self.rival_client = client_for(self.rival)
        self.buyer_client = client_for(self.buyer)
        self.admin_client = client_for(self.admin)

    # ------------------------------------------------------------------ create

    def test_officer_books_a_visit_and_the_farmer_is_told(self):
        response = self.officer_client.post(VISITS, {
            "farmer": self.farmer.pk, "farm": self.farm.pk, "village": "Kadane",
            "purpose": "Borer damage check", "description": "Bring a torch.",
            "scheduled_date": FUTURE.isoformat(), "slot": "evening",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["officer"], self.officer.pk)
        self.assertEqual(response.data["officer_name"], "officer_ava")
        self.assertEqual(response.data["farmer_name"], "grower_ramesh")
        self.assertEqual(response.data["farm_name"], "North Field")
        self.assertEqual(response.data["status"], "scheduled")
        self.assertEqual(response.data["status_display"], "Scheduled")
        self.assertEqual(response.data["slot"], "evening")
        self.assertEqual(response.data["slot_display"], "Evening")
        self.assertEqual(response.data["observation_count"], 0)
        self.assertIsNone(response.data["completed_at"])
        self.assertTrue(response.data["can_manage"])
        visit = FieldVisit.objects.get(pk=response.data["id"])
        self.assertEqual(visit.farm, self.farm)
        self.assertEqual(visit.farmer, self.farmer)
        notice = Notification.objects.filter(user=self.farmer, category="task")
        self.assertEqual(notice.count(), 1)
        self.assertEqual(notice.first().link, "/field/visits")
        self.assertIn("officer_ava", notice.first().message)

    def test_an_admin_books_on_behalf_of_an_officer_they_are_not(self):
        """`officer` is never a client claim: an administrator's own row names themselves."""
        response = self.admin_client.post(VISITS, {
            "farmer": self.farmer.pk, "village": "Kadane", "purpose": "Admin booking",
            "scheduled_date": FUTURE.isoformat(), "officer": self.officer.pk,
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["officer"], self.admin.pk)
        self.assertEqual(FieldVisit.objects.get(purpose="Admin booking").officer, self.admin)

    def test_can_flags_are_the_same_rule_the_endpoint_enforces(self):
        visit = book(self.officer, self.farmer, farm=self.farm)
        as_officer = self.officer_client.get(f"{VISITS}{visit.pk}/").data
        as_farmer = self.farmer_client.get(f"{VISITS}{visit.pk}/").data
        self.assertEqual(as_officer["can_manage"], True)
        self.assertEqual(as_officer["can_progress"], True)   # start and complete are theirs
        self.assertEqual(as_officer["can_cancel"], True)
        self.assertEqual(as_farmer["can_manage"], True)      # cancel is a real power
        self.assertEqual(as_farmer["can_progress"], False)   # ... but not start or complete
        self.assertEqual(as_farmer["can_cancel"], True)

    def test_a_farmer_or_a_buyer_cannot_book_a_visit(self):
        for client, label in ((self.farmer_client, "farmer"), (self.buyer_client, "buyer")):
            response = client.post(VISITS, {
                "farmer": self.farmer.pk, "village": "Kadane", "purpose": "Self-booking",
                "scheduled_date": FUTURE.isoformat(),
            }, format="json")
            self.assertEqual(response.status_code, 403, f"{label}: {response.data}")
            self.assertIn("Field Officer", response.data["error"]["message"])
        self.assertEqual(FieldVisit.objects.count(), 0)

    def test_an_unapproved_officer_grant_is_not_a_workspace(self):
        pending = make_user("officer_pending")
        grant_role(pending, Role.FIELD_OFFICER, is_approved=False)
        response = client_for(pending).post(VISITS, {
            "farmer": self.farmer.pk, "village": "Kadane", "purpose": "Not yet verified",
            "scheduled_date": FUTURE.isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertFalse(FieldVisit.objects.filter(purpose="Not yet verified").exists())

    def test_anonymous_cannot_read_the_workspace(self):
        self.assertEqual(APIClient().get(VISITS).status_code, 401)

    def test_required_fields(self):
        response = self.officer_client.post(VISITS, {"village": "Kadane"}, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        errors = response.data["error"]["errors"]
        for field in ("farmer", "purpose", "scheduled_date"):
            self.assertIn(field, errors, field)

    def test_a_bad_farmer_or_farm_id_is_a_400_not_a_500(self):
        response = self.officer_client.post(VISITS, {
            "farmer": 987654, "village": "Kadane", "purpose": "Ghost farmer",
            "scheduled_date": FUTURE.isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("farmer", response.data["error"]["errors"])

    # ------------------------------------------------------------------ validation

    def test_a_visit_cannot_be_booked_in_the_past(self):
        response = self.officer_client.post(VISITS, {
            "farmer": self.farmer.pk, "village": "Kadane", "purpose": "Yesterday",
            "scheduled_date": PAST.isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("scheduled_date", response.data["error"]["errors"])
        self.assertFalse(FieldVisit.objects.filter(purpose="Yesterday").exists())

    def test_the_farm_must_belong_to_the_named_farmer(self):
        response = self.officer_client.post(VISITS, {
            "farmer": self.farmer.pk, "farm": self.rival_farm.pk, "purpose": "Wrong farm",
            "scheduled_date": FUTURE.isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("grower_suresh", message_at(response, "farm"))

    def test_an_officer_cannot_visit_themselves(self):
        response = self.officer_client.post(VISITS, {
            "farmer": self.officer.pk, "village": "Kadane", "purpose": "My own field",
            "scheduled_date": FUTURE.isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("farmer", response.data["error"]["errors"])

    def test_an_account_without_the_farmer_workspace_cannot_be_visited(self):
        UserRole.objects.filter(user=self.rival, role=Role.FARMER).delete()
        response = self.officer_client.post(VISITS, {
            "farmer": self.rival.pk, "village": "Kadane", "purpose": "No workspace",
            "scheduled_date": FUTURE.isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("Farmer", message_at(response, "farmer"))

    def test_village_falls_back_to_the_farm_then_to_the_profile_then_is_required(self):
        farm_visit = self.officer_client.post(VISITS, {
            "farmer": self.farmer.pk, "farm": self.farm.pk, "purpose": "Soil check",
            "scheduled_date": FUTURE.isoformat(),
        }, format="json")
        self.assertEqual(farm_visit.status_code, 201, farm_visit.data)
        self.assertEqual(farm_visit.data["village"], "Kadane")  # the farm's own village

        addressless = make_farm(self.farmer, name="Bare Plot", village="", location="")
        without_anywhere = self.officer_client.post(VISITS, {
            "farmer": self.farmer.pk, "farm": addressless.pk, "purpose": "Mapping",
            "scheduled_date": FUTURE.isoformat(),
        }, format="json")
        self.assertEqual(without_anywhere.status_code, 400, without_anywhere.data)
        self.assertIn("village", without_anywhere.data["error"]["errors"])

        self.farmer.profile.location = "Mandvi"
        self.farmer.profile.save(update_fields=["location"])
        from_profile = self.officer_client.post(VISITS, {
            "farmer": self.farmer.pk, "farm": addressless.pk, "purpose": "Mapping",
            "scheduled_date": FUTURE.isoformat(),
        }, format="json")
        self.assertEqual(from_profile.status_code, 201, from_profile.data)
        self.assertEqual(from_profile.data["village"], "Mandvi")

    # ------------------------------------------------------------------ visibility

    def test_each_side_sees_its_own_rows_and_an_administrator_sees_all_of_them(self):
        mine = book(self.officer, self.farmer, farm=self.farm, purpose="Our survey")
        theirs = book(self.other_officer, self.rival, farm=self.rival_farm,
                      village="Anand", purpose="Their survey")

        self.assertEqual([r["id"] for r in
                          self.officer_client.get(VISITS).data["results"]], [mine.pk])
        self.assertEqual([r["id"] for r in
                          self.other_client.get(VISITS).data["results"]], [theirs.pk])
        self.assertEqual([r["id"] for r in
                          self.farmer_client.get(VISITS).data["results"]], [mine.pk])
        self.assertEqual([r["id"] for r in
                          self.rival_client.get(VISITS).data["results"]], [theirs.pk])
        self.assertEqual(self.buyer_client.get(VISITS).data["count"], 0)
        self.assertEqual(self.admin_client.get(VISITS).data["count"], 2)

    def test_a_farmer_cannot_read_another_farmer_s_visit(self):
        visit = book(self.officer, self.farmer, farm=self.farm)
        self.assertEqual(self.rival_client.get(f"{VISITS}{visit.pk}/").status_code, 404)
        self.assertEqual(self.buyer_client.get(f"{VISITS}{visit.pk}/").status_code, 404)

    def test_filters_and_the_mine_flag(self):
        soon = book(self.officer, self.farmer, farm=self.farm,
                    scheduled_date=TODAY + timedelta(days=1), purpose="Early crop walk")
        later = book(self.officer, self.farmer, village="Anand",
                     scheduled_date=TODAY + timedelta(days=20), purpose="Flowering check")
        services.start_visit(soon.pk, self.officer)

        by_status = self.officer_client.get(VISITS, {"status": "in_progress"})
        self.assertEqual([r["id"] for r in by_status.data["results"]], [soon.pk])
        by_farm = self.officer_client.get(VISITS, {"farm": self.farm.pk})
        self.assertEqual([r["id"] for r in by_farm.data["results"]], [soon.pk])
        window = self.officer_client.get(VISITS, {
            "date_from": TODAY.isoformat(), "date_to": (TODAY + timedelta(days=7)).isoformat()})
        self.assertEqual([r["id"] for r in window.data["results"]], [soon.pk])
        # A junk date is ignored rather than raising a 500 over a typo in the URL bar.
        junk = self.officer_client.get(VISITS, {"date_from": "next Tuesday"})
        self.assertEqual(junk.data["count"], 2)
        self.assertEqual(self.officer_client.get(VISITS, {"mine": "1"}).data["count"], 2)
        # For the farmer, `mine` is the visit they are being called on, not a duty list.
        as_farmer = self.farmer_client.get(VISITS, {"mine": "1"})
        self.assertEqual([r["id"] for r in as_farmer.data["results"]], [soon.pk, later.pk])
        search = self.officer_client.get(VISITS, {"search": "flowering"})
        self.assertEqual([r["id"] for r in search.data["results"]], [later.pk])

    def test_paged_envelope_is_the_project_default(self):
        for offset in range(3):
            book(self.officer, self.farmer, village=f"Village {offset}",
                 purpose=f"Round {offset}", scheduled_date=TODAY + timedelta(days=offset + 1))
        page = self.officer_client.get(VISITS, {"page_size": 2})
        self.assertEqual(set(page.data), {"count", "next", "previous", "results"})
        self.assertEqual(page.data["count"], 3)
        self.assertEqual(len(page.data["results"]), 2)
        self.assertIsNotNone(page.data["next"])

    def test_visits_are_ordered_by_the_date_they_are_booked_for(self):
        second = book(self.officer, self.farmer, scheduled_date=TODAY + timedelta(days=2),
                      purpose="Later")
        first = book(self.officer, self.farmer, scheduled_date=TODAY + timedelta(days=1),
                     purpose="Sooner", village="Anand")
        same_day = book(self.officer, self.farmer, scheduled_date=TODAY + timedelta(days=1),
                        purpose="Sooner too", village="Anand")
        ids = [r["id"] for r in self.officer_client.get(VISITS).data["results"]]
        # Same date and slot falls back to the id, so a page never shows a row twice.
        self.assertEqual(ids, [first.pk, same_day.pk, second.pk])

    # ------------------------------------------------------------------ editing

    def test_only_the_planned_fields_move_on_a_patch(self):
        visit = book(self.officer, self.farmer, farm=self.farm, purpose="Pest survey",
                     village="Kadane")
        response = self.officer_client.patch(f"{VISITS}{visit.pk}/", {
            "village": "Kadane Wadi", "purpose": "Borer check", "slot": "afternoon",
            "scheduled_date": (TODAY + timedelta(days=9)).isoformat(),
            "description": "Meet at the gate.",
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        visit.refresh_from_db()
        self.assertEqual(visit.village, "Kadane Wadi")
        self.assertEqual(visit.purpose, "Borer check")
        self.assertEqual(visit.slot, "afternoon")
        self.assertEqual(visit.scheduled_date, TODAY + timedelta(days=9))
        self.assertEqual(visit.status, FieldVisit.Status.SCHEDULED)
        self.assertEqual(visit.farm, self.farm)

    def test_a_patch_cannot_move_a_visit_to_another_farmer_or_farm(self):
        visit = book(self.officer, self.farmer, farm=self.farm)
        for field, value in (("farmer", self.rival.pk), ("farm", self.rival_farm.pk)):
            response = self.officer_client.patch(f"{VISITS}{visit.pk}/",
                                                 {field: value}, format="json")
            self.assertEqual(response.status_code, 400, f"{field}: {response.data}")
        # A farm that was never set cannot be bolted on afterwards either.
        bare = book(self.officer, self.farmer)
        self.assertEqual(self.officer_client.patch(f"{VISITS}{bare.pk}/",
                                                   {"farm": self.farm.pk},
                                                   format="json").status_code, 400)
        # `status` is read-only, so a client that sends it is ignored rather than obeyed.
        ignored = self.officer_client.patch(f"{VISITS}{visit.pk}/", {"status": "completed"},
                                           format="json")
        self.assertEqual(ignored.status_code, 200, ignored.data)
        visit.refresh_from_db()
        self.assertEqual(visit.status, FieldVisit.Status.SCHEDULED)

    def test_a_patch_cannot_move_a_visit_into_the_past(self):
        visit = book(self.officer, self.farmer)
        response = self.officer_client.patch(f"{VISITS}{visit.pk}/",
                                            {"scheduled_date": PAST.isoformat()},
                                            format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("scheduled_date", response.data["error"]["errors"])

    def test_only_the_booked_officer_or_an_admin_can_reschedule(self):
        visit = book(self.officer, self.farmer, farm=self.farm)
        url = f"{VISITS}{visit.pk}/"
        # Another officer has no row to find at all.
        self.assertEqual(self.other_client.patch(url, {"slot": "morning"},
                                                 format="json").status_code, 404)
        farmer_response = self.farmer_client.patch(url, {"slot": "morning"}, format="json")
        self.assertEqual(farmer_response.status_code, 403, farmer_response.data)
        self.assertEqual(self.admin_client.patch(url, {"slot": "morning"},
                                                 format="json").status_code, 200)

    # ------------------------------------------------------------------ status machine

    def test_visit_status_machine(self):
        visit = book(self.officer, self.farmer, farm=self.farm)
        url = f"{VISITS}{visit.pk}/"

        # A scheduled visit cannot be completed without being started.
        early = self.officer_client.post(f"{url}complete/", {"note": "Closed the survey up."},
                                        format="json")
        self.assertEqual(early.status_code, 400, early.data)
        self.assertIn("scheduled", message_at(early, "status"))

        started = self.officer_client.post(f"{url}start/", {}, format="json")
        self.assertEqual(started.status_code, 200, started.data)
        self.assertEqual(started.data["status"], "in_progress")
        self.assertEqual(started.data["status_display"], "In progress")
        self.assertTrue(started.data["can_progress"])   # complete is still theirs
        self.assertTrue(started.data["can_cancel"])

        # Starting it twice is not a thing.
        self.assertEqual(self.officer_client.post(f"{url}start/", {}, format="json")
                         .status_code, 400)
        # A re-booking is not allowed once the officer is in the field.
        self.assertEqual(self.officer_client.patch(url, {"purpose": "Anything"},
                                                   format="json").status_code, 400)

        thin = self.officer_client.post(f"{url}complete/", {"note": "ok"}, format="json")
        self.assertEqual(thin.status_code, 400, thin.data)
        self.assertIn("note", thin.data["error"]["errors"])

        done = self.officer_client.post(f"{url}complete/",
                                       {"note": "Two borer hits per plant; spray tonight."},
                                       format="json")
        self.assertEqual(done.status_code, 200, done.data)
        self.assertEqual(done.data["status"], "completed")
        self.assertEqual(done.data["outcome"], "Two borer hits per plant; spray tonight.")
        self.assertIsNotNone(done.data["completed_at"])
        visit.refresh_from_db()
        self.assertIsNotNone(visit.completed_at)
        # Completed is terminal, for the officer and for an administrator alike.
        self.assertEqual(self.officer_client.post(f"{url}cancel/",
                                                 {"note": "Second thoughts."},
                                                 format="json").status_code, 400)
        self.assertEqual(self.admin_client.post(f"{url}start/", {}, format="json")
                         .status_code, 400)

    def test_the_farmer_may_cancel_but_never_start_or_complete(self):
        visit = book(self.officer, self.farmer, farm=self.farm)
        url = f"{VISITS}{visit.pk}/"
        self.assertEqual(self.farmer_client.post(f"{url}start/", {}, format="json")
                         .status_code, 403)
        cancelled = self.farmer_client.post(f"{url}cancel/",
                                           {"note": "Harvest started that week."},
                                           format="json")
        self.assertEqual(cancelled.status_code, 200, cancelled.data)
        visit.refresh_from_db()
        self.assertEqual(visit.status, FieldVisit.Status.CANCELLED)
        self.assertIn("Harvest started that week.", visit.outcome)
        self.assertIn("grower_ramesh", visit.outcome)
        # The officer is told; the farmer is not told about their own decision twice.
        self.assertEqual(Notification.objects.filter(user=self.officer,
                                                    category="task").count(), 1)
        self.assertEqual(Notification.objects.filter(user=self.farmer).count(), 1)

    def test_an_outsider_cannot_cancel_a_visit_at_all(self):
        visit = book(self.officer, self.farmer, farm=self.farm)
        for client, label in ((self.rival_client, "another farmer"),
                              (self.buyer_client, "a buyer"),
                              (self.other_client, "another officer")):
            response = client.post(f"{VISITS}{visit.pk}/cancel/",
                                   {"note": "Not mine to cancel."}, format="json")
            self.assertEqual(response.status_code, 404, f"{label}: {response.data}")
        visit.refresh_from_db()
        self.assertEqual(visit.status, FieldVisit.Status.SCHEDULED)

    def test_an_admin_cancelling_tells_both_parties(self):
        visit = book(self.officer, self.farmer, farm=self.farm)
        response = self.admin_client.post(f"{VISITS}{visit.pk}/cancel/",
                                         {"note": "Road closed for the festival."},
                                         format="json")
        self.assertEqual(response.status_code, 200, response.data)
        for user in (self.officer, self.farmer):
            latest = Notification.objects.filter(user=user,
                                                category="task").order_by("-id").first()
            self.assertIn("cancelled", latest.message.lower())

    def test_a_cancelled_visit_cannot_be_started_again(self):
        visit = book(self.officer, self.farmer, farm=self.farm)
        services.cancel_visit(visit.pk, self.officer)
        response = self.officer_client.post(f"{VISITS}{visit.pk}/start/", {}, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertFalse(self.officer_client.get(f"{VISITS}{visit.pk}/").data["can_manage"])

    def test_observation_count_is_live_on_the_visit(self):
        visit = book(self.officer, self.farmer, farm=self.farm)
        self.assertEqual(self.officer_client.get(f"{VISITS}{visit.pk}/")
                         .data["observation_count"], 0)
        record(self.officer, self.farm, visit=visit)
        record(self.officer, self.farm, visit=visit, severity=CropObservation.Severity.HIGH)
        self.assertEqual(self.officer_client.get(f"{VISITS}{visit.pk}/")
                         .data["observation_count"], 2)
        self.assertEqual(self.farmer_client.get(VISITS).data["results"][0]
                         ["observation_count"], 2)

    def test_put_is_not_offered_on_the_visits_endpoint(self):
        visit = book(self.officer, self.farmer, farm=self.farm)
        response = self.officer_client.put(f"{VISITS}{visit.pk}/",
                                          {"purpose": "Whole-row replace"}, format="json")
        self.assertEqual(response.status_code, 405, response.data)

    def test_delete_is_not_offered_on_the_visits_endpoint(self):
        visit = book(self.officer, self.farmer, farm=self.farm)
        self.assertEqual(self.officer_client.delete(f"{VISITS}{visit.pk}/").status_code, 405)
        self.assertEqual(self.admin_client.delete(f"{VISITS}{visit.pk}/").status_code, 405)


class ObservationApiTests(TestCase):
    def setUp(self):
        self.officer = make_officer("officer_iris")
        self.other_officer = make_officer("officer_amir")
        self.farmer = make_user("grower_meena", email="m@example.com")
        self.rival = make_user("grower_raja", email="ra@example.com")
        self.admin = make_user("root_obs", email="ro@example.com", is_staff=True)
        self.farm = make_farm(self.farmer, name="East Field")
        self.rival_farm = make_farm(self.rival, name="West Field")
        self.visit = book(self.officer, self.farmer, farm=self.farm)
        self.clients = {
            "officer": client_for(self.officer), "other": client_for(self.other_officer),
            "farmer": client_for(self.farmer), "rival": client_for(self.rival),
            "admin": client_for(self.admin),
        }

    def post_observation(self, who, **overrides):
        body = {"visit": self.visit.pk, "farm": self.farm.pk, "crop": "Cotton",
                "observation_type": "pest", "severity": "high",
                "notes": "Three whitefly colonies under the leaves.",
                "observed_on": TODAY.isoformat(), "follow_up_required": True}
        body.update(overrides)
        return self.clients[who].post(OBSERVATIONS, body, format="json")

    def test_officer_records_an_observation_and_the_farmer_is_told(self):
        response = self.post_observation("officer")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["recorded_by"], self.officer.pk)
        self.assertEqual(response.data["recorded_by_name"], "officer_iris")
        self.assertEqual(response.data["farm_name"], "East Field")
        self.assertEqual(response.data["observation_type_display"], "Pest")
        self.assertEqual(response.data["severity_display"], "High")
        self.assertEqual(response.data["visit"], self.visit.pk)
        self.assertIn(f"Visit #{self.visit.pk}", response.data["visit_label"])
        self.assertIn("Kadane", response.data["visit_label"])
        self.assertTrue(response.data["follow_up_required"])
        self.assertTrue(response.data["can_manage"])
        # The booking in setUp already told this farmer about the visit, so read the
        # observation's own notification by the page it points at.
        notice = Notification.objects.filter(user=self.farmer, category="task",
                                             link="/field/observations")
        self.assertEqual(notice.count(), 1)

    def test_observed_on_defaults_to_today_and_a_visit_is_optional(self):
        response = self.clients["officer"].post(OBSERVATIONS, {
            "farm": self.farm.pk, "crop": "Onion", "observation_type": "water",
            "severity": "low",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertIsNone(response.data["visit"])
        self.assertIsNone(response.data["visit_label"])
        self.assertEqual(response.data["observed_on"], TODAY.isoformat())
        self.assertFalse(response.data["follow_up_required"])
        # An unflagged reading tells the farmer as general news, not as a task.
        self.assertEqual(Notification.objects.filter(user=self.farmer,
                                                    category="general").count(), 1)

    def test_an_officer_may_record_on_a_farm_they_was_not_booked_on(self):
        response = self.post_observation("officer", visit=None, farm=self.rival_farm.pk)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["farm_name"], "West Field")
        # The rival now reads their own farm's reading; the visiting officer owns it.
        self.assertEqual(self.clients["rival"].get(OBSERVATIONS).data["count"], 1)
        self.assertFalse(self.clients["rival"].get(
            f"{OBSERVATIONS}{response.data['id']}/").data["can_manage"])

    def test_the_farm_owner_reads_their_own_but_cannot_write(self):
        observation = record(self.officer, self.farm)
        url = f"{OBSERVATIONS}{observation.pk}/"
        reading = self.clients["farmer"].get(url)
        self.assertEqual(reading.status_code, 200, reading.data)
        self.assertFalse(reading.data["can_manage"])
        self.assertEqual([r["id"] for r in self.clients["farmer"].get(OBSERVATIONS)
                          .data["results"]], [observation.pk])
        # A farmer reading their own farm's row is a party to it, so the answer to a write is
        # the workspace refusal - 403 with the reason - not a silent 404.
        refused = self.clients["farmer"].patch(url, {"severity": "low"}, format="json")
        self.assertEqual(refused.status_code, 403, refused.data)
        self.assertIn("Field Officer", refused.data["error"]["message"])
        self.assertEqual(self.clients["farmer"].delete(url).status_code, 403)
        self.assertEqual(CropObservation.objects.filter(pk=observation.pk).count(), 1)
        self.assertEqual(self.clients["rival"].get(url).status_code, 404)
        self.assertEqual(self.clients["rival"].get(OBSERVATIONS).data["count"], 0)
        self.assertEqual(self.clients["other"].get(OBSERVATIONS).data["count"], 0)
        self.assertEqual(self.clients["admin"].get(OBSERVATIONS).data["count"], 1)

    def test_only_the_recorder_or_an_admin_edits_a_reading(self):
        observation = record(self.officer, self.farm)
        url = f"{OBSERVATIONS}{observation.pk}/"
        self.assertEqual(self.clients["other"].patch(url, {"severity": "low"},
                                                     format="json").status_code, 404)
        corrected = self.clients["officer"].patch(
            url, {"severity": "low", "notes": "Counted again: only one colony."},
            format="json")
        self.assertEqual(corrected.status_code, 200, corrected.data)
        self.assertEqual(corrected.data["severity"], "low")
        self.assertEqual(corrected.data["severity_display"], "Low")
        # The farm an observation was recorded on does not move.
        self.assertEqual(self.clients["officer"].patch(url, {"farm": self.rival_farm.pk},
                                                       format="json").status_code, 400)
        self.assertEqual(self.clients["admin"].delete(url).status_code, 204)
        self.assertFalse(CropObservation.objects.filter(pk=observation.pk).exists())
        self.assertEqual(Notification.objects.filter(
            user=self.farmer, title="An observation was withdrawn").count(), 1)

    def test_bad_input_is_refused_by_the_server(self):
        foreign_visit = FieldVisit.objects.create(
            officer=self.other_officer, farmer=self.rival, farm=self.rival_farm,
            village="Anand", purpose="Their visit", scheduled_date=FUTURE,
        )
        cases = (
            ({"observation_type": "ghost"}, "observation_type"),
            ({"severity": "critical"}, "severity"),
            ({"crop": ""}, "crop"),
            ({"farm": ""}, "farm"),
            ({"farm": 999999}, "farm"),
            ({"observed_on": "not-a-date"}, "observed_on"),
            ({"observed_on": (TODAY + timedelta(days=2)).isoformat()}, "observed_on"),
            ({"visit": foreign_visit.pk}, "visit"),
        )
        for overrides, field in cases:
            response = self.post_observation("officer", **overrides)
            self.assertEqual(response.status_code, 400, f"{overrides}: {response.data}")
            self.assertIn(field, response.data["error"]["errors"], field)
        self.assertEqual(CropObservation.objects.count(), 0)

    def test_a_farmer_cannot_record_an_observation(self):
        response = self.post_observation("farmer")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(CropObservation.objects.count(), 0)

    def test_filters_over_observations(self):
        old = record(self.officer, self.farm, crop="Sorghum",
                     severity=CropObservation.Severity.LOW,
                     observed_on=TODAY - timedelta(days=5))
        high = record(self.officer, self.farm, crop="Cotton",
                      observation_type=CropObservation.ObservationType.DISEASE,
                      severity=CropObservation.Severity.HIGH)
        linked = record(self.officer, self.farm, crop="Maize", visit=self.visit)
        by_severity = self.clients["officer"].get(OBSERVATIONS, {"severity": "high"})
        self.assertEqual([r["id"] for r in by_severity.data["results"]], [high.pk])
        by_crop = self.clients["officer"].get(OBSERVATIONS, {"crop": "sorghum"})
        self.assertEqual([r["id"] for r in by_crop.data["results"]], [old.pk])
        by_visit = self.clients["officer"].get(OBSERVATIONS, {"visit": self.visit.pk})
        self.assertEqual([r["id"] for r in by_visit.data["results"]], [linked.pk])
        by_farm = self.clients["officer"].get(OBSERVATIONS, {"farm": self.farm.pk})
        self.assertEqual(by_farm.data["count"], 3)
        window = self.clients["officer"].get(OBSERVATIONS, {
            "date_from": TODAY.isoformat(), "date_to": TODAY.isoformat()})
        self.assertEqual(window.data["count"], 2)
        flagged = self.clients["officer"].get(OBSERVATIONS, {"follow_up_required": "1"})
        self.assertEqual(flagged.data["count"], 0)

    def test_an_observation_can_be_linked_to_a_follow_up_label(self):
        observation = record(self.officer, self.farm)
        task = raise_task(self.officer, self.farmer, farm=self.farm,
                          observation=observation)
        body = self.clients["farmer"].get(f"{FOLLOW_UPS}{task.pk}/").data
        self.assertIn("Pest on Sugarcane", body["observation_label"])
        self.assertEqual(body["farm_name"], "East Field")


class FollowUpApiTests(TestCase):
    def setUp(self):
        self.officer = make_officer("officer_kavita")
        self.partner = make_officer("officer_dev")
        self.farmer = make_user("grower_anil", email="a@example.com")
        self.rival = make_user("grower_sunil", email="su@example.com")
        self.admin = make_user("root_fu", email="rfu@example.com", is_staff=True)
        self.farm = make_farm(self.farmer, name="River Field")
        self.rival_farm = make_farm(self.rival, name="Hill Field")
        self.observation = record(self.officer, self.farm)
        self.clients = {"officer": client_for(self.officer),
                        "partner": client_for(self.partner),
                        "farmer": client_for(self.farmer), "rival": client_for(self.rival),
                        "admin": client_for(self.admin)}

    def post_task(self, who, **overrides):
        body = {"title": "Buy the recommended insecticide", "description": "2 litres.",
                "farmer": self.farmer.pk, "farm": self.farm.pk,
                "observation": self.observation.pk, "due_date": FUTURE.isoformat()}
        body.update(overrides)
        return self.clients[who].post(FOLLOW_UPS, body, format="json")

    def test_officer_raises_a_task_and_holds_it_by_default(self):
        response = self.post_task("officer")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["assigned_to"], self.officer.pk)
        self.assertEqual(response.data["assigned_to_name"], "officer_kavita")
        self.assertEqual(response.data["farmer_name"], "grower_anil")
        self.assertEqual(response.data["farm_name"], "River Field")
        self.assertEqual(response.data["status"], "open")
        self.assertEqual(response.data["status_display"], "Open")
        self.assertFalse(response.data["is_overdue"])
        self.assertTrue(response.data["can_manage"])
        self.assertTrue(response.data["can_progress"])
        self.assertIsNone(response.data["completed_at"])
        self.assertEqual(response.data["cancellation_note"], "")
        self.assertEqual(Notification.objects.filter(user=self.farmer,
                                                    category="task").count(), 1)

    def test_a_task_can_be_assigned_to_another_officer(self):
        response = self.post_task("officer", assigned_to=self.partner.pk)
        self.assertEqual(response.status_code, 201, response.data)
        task = FollowUpTask.objects.get(pk=response.data["id"])
        self.assertEqual(task.assigned_to, self.partner)
        # The assignee reads it, the farmer reads it, nobody else has a row to find.
        self.assertEqual(self.clients["partner"].get(f"{FOLLOW_UPS}{task.pk}/").status_code, 200)
        self.assertEqual(self.clients["farmer"].get(f"{FOLLOW_UPS}{task.pk}/").status_code, 200)
        self.assertEqual(self.clients["rival"].get(f"{FOLLOW_UPS}{task.pk}/").status_code, 404)
        self.assertEqual(self.clients["rival"].get(FOLLOW_UPS).data["count"], 0)
        self.assertEqual(self.clients["admin"].get(FOLLOW_UPS).data["count"], 1)

    def test_the_farmer_may_cancel_a_task_but_not_do_the_work(self):
        task = raise_task(self.officer, self.farmer)
        url = f"{FOLLOW_UPS}{task.pk}/"
        self.assertEqual(self.clients["farmer"].post(f"{url}start/", {}, format="json")
                         .status_code, 403)
        cancelled = self.clients["farmer"].post(f"{url}cancel/",
                                               {"note": "Already sprayed last week."},
                                               format="json")
        self.assertEqual(cancelled.status_code, 200, cancelled.data)
        self.assertEqual(cancelled.data["status"], "cancelled")
        self.assertEqual(cancelled.data["cancellation_note"], "Already sprayed last week.")
        task.refresh_from_db()
        self.assertEqual(task.cancellation_note, "Already sprayed last week.")
        # The assignee is told; the farmer is not told about their own decision.
        self.assertEqual(Notification.objects.filter(user=self.officer,
                                                    category="task").count(), 1)

    def test_follow_up_status_machine(self):
        task = raise_task(self.officer, self.farmer)
        url = f"{FOLLOW_UPS}{task.pk}/"
        # open -> done is not a legal move.
        self.assertEqual(self.clients["officer"].post(f"{url}complete/", {}, format="json")
                         .status_code, 400)
        started = self.clients["officer"].post(f"{url}start/", {}, format="json")
        self.assertEqual(started.status_code, 200, started.data)
        self.assertEqual(started.data["status"], "in_progress")
        done = self.clients["officer"].post(f"{url}complete/", {}, format="json")
        self.assertEqual(done.status_code, 200, done.data)
        self.assertEqual(done.data["status"], "done")
        self.assertIsNotNone(done.data["completed_at"])
        self.assertFalse(done.data["can_manage"])
        self.assertFalse(done.data["is_overdue"])
        self.assertEqual(self.clients["officer"].post(
            f"{url}cancel/", {"note": "Too late to matter."}, format="json").status_code, 400)
        self.assertEqual(self.clients["officer"].patch(url, {"title": "Rewritten"},
                                                      format="json").status_code, 400)

    def test_another_officer_cannot_even_see_somebody_s_task(self):
        task = raise_task(self.officer, self.farmer)
        response = self.clients["partner"].post(f"{FOLLOW_UPS}{task.pk}/start/", {},
                                                format="json")
        self.assertEqual(response.status_code, 404, response.data)
        task.refresh_from_db()
        self.assertEqual(task.status, FollowUpTask.Status.OPEN)
        # An administrator may start it, and both the assignee and the farmer are told.
        self.assertEqual(self.clients["admin"].post(f"{FOLLOW_UPS}{task.pk}/start/", {},
                                                    format="json").status_code, 200)

    def test_validation_of_a_follow_up(self):
        UserRole.objects.filter(user=self.rival, role=Role.FARMER).delete()
        foreign = make_user("grower_nirmal", email="gn@example.com")
        UserRole.objects.filter(user=foreign, role=Role.FARMER).delete()
        cases = (
            ({"due_date": None}, "due_date"),
            ({"title": ""}, "title"),
            ({"farmer": None}, "farmer"),
            ({"farmer": foreign.pk}, "farmer"),          # no Farmer workspace to owe a task to
            ({"farm": self.rival_farm.pk}, "farm"),      # another farmer's land
            ({"observation": 987654}, "observation"),
        )
        for overrides, field in cases:
            response = self.post_task("officer", **overrides)
            self.assertEqual(response.status_code, 400, f"{overrides}: {response.data}")
            self.assertIn(field, response.data["error"]["errors"], field)
        self.assertEqual(FollowUpTask.objects.count(), 0)

    def test_an_observation_about_another_farmer_cannot_be_linked(self):
        foreign = record(self.officer, self.rival_farm)
        response = self.post_task("officer", observation=foreign.pk)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("observation", response.data["error"]["errors"])

    def test_a_farmer_cannot_raise_a_task(self):
        response = self.post_task("farmer")
        self.assertEqual(response.status_code, 403, response.data)
        self.assertEqual(FollowUpTask.objects.count(), 0)

    def test_a_past_due_date_is_allowed_and_the_task_is_then_overdue(self):
        response = self.post_task("officer", due_date=PAST.isoformat())
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(response.data["is_overdue"])
        listed = self.clients["officer"].get(FOLLOW_UPS, {"overdue": "1"})
        self.assertEqual([r["id"] for r in listed.data["results"]], [response.data["id"]])
        self.assertEqual(self.clients["officer"].get(FOLLOW_UPS, {"overdue": "0"})
                         .data["count"], 0)
        # A done task is never overdue, whatever its date says.
        services.start_follow_up(response.data["id"], self.officer)
        services.complete_follow_up(response.data["id"], self.officer)
        self.assertEqual(self.clients["officer"].get(FOLLOW_UPS, {"overdue": "1"})
                         .data["count"], 0)

    def test_filters_over_follow_ups(self):
        soon = raise_task(self.officer, self.farmer, farm=self.farm,
                          due_date=TODAY - timedelta(days=1))
        later = raise_task(self.officer, self.farmer, due_date=FUTURE,
                           title="Bring the soil sample")
        services.start_follow_up(later.pk, self.officer)
        self.assertEqual([r["id"] for r in self.clients["officer"]
                          .get(FOLLOW_UPS, {"status": "open"}).data["results"]], [soon.pk])
        self.assertEqual([r["id"] for r in self.clients["officer"]
                          .get(FOLLOW_UPS, {"farm": self.farm.pk}).data["results"]], [soon.pk])
        self.assertEqual(self.clients["farmer"].get(FOLLOW_UPS, {"mine": "1"}).data["count"], 2)
        window = self.clients["officer"].get(FOLLOW_UPS, {
            "date_from": FUTURE.isoformat(), "date_to": FUTURE.isoformat()})
        self.assertEqual([r["id"] for r in window.data["results"]], [later.pk])

    def test_a_patch_can_reassign_or_move_the_date(self):
        task = raise_task(self.officer, self.farmer)
        moved = self.clients["officer"].patch(f"{FOLLOW_UPS}{task.pk}/", {
            "title": "Buy the recommended insecticide (2 litres)",
            "due_date": (FUTURE + timedelta(days=2)).isoformat(),
            "assigned_to": self.partner.pk,
        }, format="json")
        self.assertEqual(moved.status_code, 200, moved.data)
        self.assertEqual(moved.data["assigned_to_name"], "officer_dev")
        self.assertEqual(moved.data["due_date"], (FUTURE + timedelta(days=2)).isoformat())
        # Handed over, the task now belongs to the new assignee's list rather than both.
        self.assertTrue(self.clients["partner"].get(f"{FOLLOW_UPS}{task.pk}/")
                        .data["can_progress"])
        self.assertEqual(self.clients["officer"].get(FOLLOW_UPS).data["count"], 0)

    def test_a_patch_cannot_move_a_task_to_another_farmer(self):
        task = raise_task(self.officer, self.farmer)
        response = self.clients["officer"].patch(f"{FOLLOW_UPS}{task.pk}/",
                                                 {"farmer": self.rival.pk}, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("farmer", response.data["error"]["errors"])
        task.refresh_from_db()
        self.assertEqual(task.farmer, self.farmer)

    def test_delete_is_not_offered_on_the_follow_ups_endpoint(self):
        task = raise_task(self.officer, self.farmer)
        self.assertEqual(self.clients["officer"].delete(f"{FOLLOW_UPS}{task.pk}/")
                         .status_code, 405)


class FieldDashboardTests(TestCase):
    def setUp(self):
        self.officer = make_officer("officer_dash")
        self.rival = make_officer("officer_rival")
        self.farmer = make_user("grower_dash", email="gd@example.com")
        self.other_farmer = make_user("grower_rival", email="gr@example.com")
        self.farm = make_farm(self.farmer, name="Dash Field")

    def test_metric_keys_are_exactly_the_contract_and_an_empty_workspace_is_zeros(self):
        payload = build(self.officer, TODAY)
        self.assertEqual([item["key"] for item in payload["metrics"]], [
            "visits_scheduled", "visits_done", "observations_recorded", "high_severity",
            "open_follow_ups", "overdue_follow_ups", "farmers_visited", "villages_covered",
        ])
        self.assertEqual([item["value"] for item in payload["metrics"]], [0] * 8)
        for item in payload["metrics"]:
            self.assertEqual(set(item), {"key", "label", "value", "hint"})
            self.assertTrue(item["label"], item["key"])
        self.assertEqual(set(payload["focus"]), {"title", "items"})
        self.assertEqual(payload["focus"]["items"], [])
        self.assertIsInstance(payload["focus"]["title"], str)
        self.assertEqual(metrics_of(payload)["overdue_follow_ups"]["hint"],
                         f"past their due date as of {TODAY.isoformat()}")

    def test_counts_are_the_caller_s_own_rows(self):
        cancelled = book(self.officer, self.farmer, purpose="Late survey",
                         scheduled_date=TODAY + timedelta(days=2))
        book(self.officer, self.farmer, purpose="Their own", village="Anand",
             scheduled_date=TODAY + timedelta(days=6))
        finished = book(self.officer, self.farmer, purpose="Closed case", village="Mandvi",
                        scheduled_date=TODAY + timedelta(days=1))
        services.start_visit(finished.pk, self.officer)
        services.complete_visit(finished.pk, self.officer, note="No borer left after the spray.")
        services.cancel_visit(cancelled.pk, self.officer, note="Farmer was away.")

        record(self.officer, self.farm)
        record(self.officer, self.farm, severity=CropObservation.Severity.HIGH,
               follow_up_required=True)
        record(self.rival, self.farm, crop="Maize")

        raise_task(self.officer, self.farmer, due_date=FUTURE)
        raise_task(self.officer, self.farmer, due_date=PAST, title="Replace the traps")
        raise_task(self.rival, self.other_farmer, title="Not this officer's")

        metrics = metrics_of(build(self.officer, TODAY))
        self.assertEqual(metrics["visits_scheduled"]["value"], 1)
        self.assertEqual(metrics["visits_done"]["value"], 1)
        self.assertEqual(metrics["observations_recorded"]["value"], 2)
        self.assertEqual(metrics["high_severity"]["value"], 1)
        self.assertEqual(metrics["open_follow_ups"]["value"], 2)
        self.assertEqual(metrics["overdue_follow_ups"]["value"], 1)
        # Only a completed visit counts as having met a farmer or covered a village.
        self.assertEqual(metrics["farmers_visited"]["value"], 1)
        self.assertEqual(metrics["villages_covered"]["value"], 1)

        rival_metrics = metrics_of(build(self.rival, TODAY))
        self.assertEqual(rival_metrics["observations_recorded"]["value"], 1)
        self.assertEqual(rival_metrics["open_follow_ups"]["value"], 1)
        self.assertEqual(rival_metrics["visits_done"]["value"], 0)
        self.assertEqual(rival_metrics["farmers_visited"]["value"], 0)

    def test_focus_is_real_rows_overdue_first_and_capped_at_five(self):
        for offset in range(7):
            book(self.officer, self.farmer, village=f"V{offset}",
                 purpose=f"Standing visit {offset}",
                 scheduled_date=TODAY + timedelta(days=offset + 1))
        for offset in range(3):
            raise_task(self.officer, self.farmer, title=f"Trap job {offset}",
                       due_date=TODAY - timedelta(days=offset + 1))
        focus = build(self.officer, TODAY)["focus"]
        self.assertEqual(len(focus["items"]), 5)
        self.assertEqual(set(focus["items"][0]), {"label", "hint", "to"})
        # The three overdue tasks lead, oldest first, then the two nearest visits.
        self.assertEqual([item["to"] for item in focus["items"]],
                         ["/field/follow-ups"] * 3 + ["/field/visits"] * 2)
        self.assertIn("Overdue since", focus["items"][0]["hint"])
        self.assertEqual(focus["items"][0]["label"], "Trap job 2")
        self.assertIn("Standing visit 0", focus["items"][3]["label"])
        self.assertIn("morning", focus["items"][3]["hint"])
        # A cancelled visit never appears as work still to do, and the fifth focus slot is
        # simply the next visit in the diary.
        services.cancel_visit(FieldVisit.objects.filter(purpose="Standing visit 0").first().pk,
                              self.officer)
        self.assertEqual([item["label"] for item in build(self.officer, TODAY)["focus"]["items"]
                          if item["to"] == "/field/visits"],
                         ["Standing visit 1 at V1", "Standing visit 2 at V2"])

    def test_an_observation_flagged_without_a_task_reaches_the_focus_list(self):
        observation = record(self.officer, self.farm, follow_up_required=True,
                             severity=CropObservation.Severity.HIGH)
        items = build(self.officer, TODAY)["focus"]["items"]
        self.assertEqual([item["to"] for item in items], ["/field/observations"])
        self.assertIn("no follow-up raised", items[0]["hint"])

        raise_task(self.officer, self.farmer, observation=observation, farm=self.farm,
                   title="Spray the aphids", due_date=PAST)
        items = build(self.officer, TODAY)["focus"]["items"]
        self.assertEqual([item["to"] for item in items], ["/field/follow-ups"])

    def test_an_administrator_s_own_view_is_still_their_own_rows(self):
        """Platform-wide numbers belong to `dashboards/services.py`, not to this card."""
        admin = make_user("root_dash", email="rd@example.com", is_staff=True)
        grant_role(admin, Role.ADMIN)
        book(self.officer, self.farmer)
        metrics = metrics_of(build(admin, TODAY))
        self.assertEqual([item["value"] for item in metrics.values()], [0] * 8)

    def test_builder_is_registered_and_the_endpoint_serves_the_workspace(self):
        from dashboards.registry import BUILDERS
        from dashboards.services import build_dashboard

        self.assertIs(BUILDERS.get(Role.FIELD_OFFICER), build)
        payload = build_dashboard(self.officer, Role.FIELD_OFFICER)
        self.assertEqual(payload["role"], "field_officer")
        self.assertEqual(payload["role_label"], "Field Officer")
        self.assertEqual(payload["source"], "this installation's SQLite database")
        self.assertEqual(metrics_of(payload)["visits_scheduled"]["value"], 0)

        book(self.officer, self.farmer)
        response = auth_client(self.officer).get("/api/v1/dashboard/",
                                                 {"role": "field_officer"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(response.data["success"])
        self.assertEqual([item["key"] for item in response.data["metrics"]][0],
                         "visits_scheduled")
        self.assertEqual(metrics_of(response.data)["visits_scheduled"]["value"], 1)

        # An account that never held the workspace is refused, not silently narrowed.
        farmer_only = make_user("grower_plain", email="gp@example.com")
        refused = auth_client(farmer_only).get("/api/v1/dashboard/", {"role": "field_officer"})
        self.assertEqual(refused.status_code, 403, refused.data)
        self.assertIn("field_officer", refused.data["error"]["message"])

    def test_the_chosen_workspace_reaches_the_default_dashboard_call(self):
        switch_workspace(self.officer, Role.FIELD_OFFICER)
        response = auth_client(self.officer).get("/api/v1/dashboard/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["role"], "field_officer")
        self.assertEqual(len(response.data["metrics"]), 8)
        self.assertEqual(response.data["focus"]["items"], [])


class ModelAndUrlContractTests(TestCase):
    """The names the React pages and the Django admin are written against."""

    def test_paths_reverse_to_the_contract_routes(self):
        """`config/urls.py` mounts the API under the `api-v1` namespace, which is how a router
        name is looked up; the paths themselves are what the React client calls."""
        from django.urls import reverse

        def path(name, pk=None):
            return reverse(f"api-v1:{name}", args=[pk] if pk else [])

        self.assertEqual(path("fieldvisit-list"), "/api/v1/field/visits/")
        self.assertEqual(path("fieldvisit-detail", 1), "/api/v1/field/visits/1/")
        self.assertEqual(path("fieldvisit-start", 1), "/api/v1/field/visits/1/start/")
        self.assertEqual(path("fieldvisit-complete", 1), "/api/v1/field/visits/1/complete/")
        self.assertEqual(path("fieldvisit-cancel", 1), "/api/v1/field/visits/1/cancel/")
        self.assertEqual(path("cropobservation-list"), "/api/v1/field/observations/")
        self.assertEqual(path("cropobservation-detail", 1), "/api/v1/field/observations/1/")
        self.assertEqual(path("followup-list"), "/api/v1/field/follow-ups/")
        self.assertEqual(path("followup-start", 1), "/api/v1/field/follow-ups/1/start/")
        self.assertEqual(path("followup-complete", 1), "/api/v1/field/follow-ups/1/complete/")
        self.assertEqual(path("followup-cancel", 1), "/api/v1/field/follow-ups/1/cancel/")

    def test_writable_serializer_fields_are_exactly_the_contract_write_lists(self):
        from field_operations.serializers import (CropObservationSerializer,
                                                  FieldVisitSerializer, FollowUpSerializer)

        for serializer_class, writable in (
            (FieldVisitSerializer, {"farmer", "farm", "village", "purpose", "description",
                                    "scheduled_date", "slot"}),
            (CropObservationSerializer, {"visit", "farm", "crop", "observation_type",
                                         "severity", "notes", "observed_on",
                                         "follow_up_required"}),
            (FollowUpSerializer, {"title", "description", "farmer", "farm", "observation",
                                  "assigned_to", "due_date"}),
        ):
            serializer = serializer_class()
            writable_now = {name for name, field in serializer.fields.items()
                            if not field.read_only}
            self.assertEqual(writable_now, writable, serializer_class.__name__)

    def test_model_meta_and_choices_match_the_contract(self):
        self.assertEqual(FieldVisit._meta.ordering, ["scheduled_date", "slot"])
        self.assertEqual(CropObservation._meta.ordering, ["-observed_on", "-created_at"])
        self.assertEqual(FollowUpTask._meta.ordering, ["due_date", "-created_at"])
        self.assertEqual([value for value, _ in FieldVisit.Status.choices],
                         ["scheduled", "in_progress", "completed", "cancelled"])
        self.assertEqual([value for value, _ in FollowUpTask.Status.choices],
                         ["open", "in_progress", "done", "cancelled"])
        self.assertEqual([value for value, _ in CropObservation.ObservationType.choices],
                         ["pest", "disease", "nutrient", "water", "growth", "other"])
        self.assertEqual([value for value, _ in CropObservation.Severity.choices],
                         ["low", "medium", "high"])

    def test_a_model_form_cannot_save_an_impossible_visit(self):
        """`clean()` holds the same rules the API does, so the Django admin cannot drift."""
        from django.core.exceptions import ValidationError

        officer = make_officer("officer_clean")
        farmer = make_user("grower_clean", email="gc@example.com")
        foreign_farm = make_farm(make_user("grower_other", email="go@example.com"))
        visit = FieldVisit(officer=officer, farmer=farmer, farm=foreign_farm,
                           village="Kadane", purpose="Admin form",
                           scheduled_date=TODAY + timedelta(days=1))
        with self.assertRaises(ValidationError) as caught:
            visit.clean()
        self.assertIn("farm", caught.exception.message_dict)

        task = FollowUpTask(title="Wrong side", farmer=farmer, farm=foreign_farm,
                            due_date=FUTURE)
        with self.assertRaises(ValidationError) as caught:
            task.clean()
        self.assertIn("farm", caught.exception.message_dict)

    def test_service_rejects_an_unknown_patch_field(self):
        from rest_framework.exceptions import ValidationError as ApiError

        officer = make_officer("officer_guard")
        farmer = make_user("grower_guard", email="gg@example.com")
        visit = book(officer, farmer)
        with self.assertRaises(ApiError):
            services.update_visit(visit.pk, officer, status="completed")
