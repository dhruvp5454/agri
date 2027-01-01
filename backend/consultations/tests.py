import shutil
import tempfile
from datetime import timedelta
from unittest.mock import patch

from accounts.models import Role
from accounts.services import grant_role
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from notifications.models import Notification
from rest_framework.test import APIClient

from consultations.models import (
    STATUS_NOTE,
    ConsultationRequest,
    ExpertAvailability,
    ExpertProfile,
)


class ConsultationBaseTest(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = User.objects.create_user("farmer", "f@example.com", "StrongPass!234")
        self.other_farmer = User.objects.create_user("other", "o@example.com", "StrongPass!234")
        self.staff = User.objects.create_user(
            "reviewer", "r@example.com", "StrongPass!234", is_staff=True
        )
        self.farmer_client = self.auth(self.farmer)
        self.other_client = self.auth(self.other_farmer)
        self.staff_client = self.auth(self.staff)
        self.anon = APIClient()

        self.open_date = (timezone.localdate() + timedelta(days=5)).isoformat()
        self.request_row = ConsultationRequest.objects.create(
            farmer=self.farmer,
            topic="Yellowing cotton leaves",
            description="Two acres, black soil, leaves curling since the last rain.",
            preferred_date=timezone.localdate() + timedelta(days=3),
            slot="morning",
            contact_preference="phone",
        )

    @staticmethod
    def auth(user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def payload(self, **overrides):
        data = {
            "topic": "Borewell salinity in wheat",
            "description": "TWS of the water reads high and wheat is stunting in patches.",
            "preferred_date": self.open_date,
            "slot": "evening",
            "contact_preference": "in_app",
            "farmer_notes": "Soil test report available on request.",
        }
        data.update(overrides)
        return data


class AccessControlTests(ConsultationBaseTest):
    def test_authentication_required(self):
        self.assertIn(self.anon.get("/api/v1/consultations/").status_code, (401, 403))

    def test_list_shows_only_own_requests(self):
        ConsultationRequest.objects.create(
            farmer=self.other_farmer, topic="Groundnut pod borer",
            description="Damage seen after the rains in the low field.",
            preferred_date=timezone.localdate() + timedelta(days=2),
        )
        res = self.farmer_client.get("/api/v1/consultations/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["id"], self.request_row.id)

    def test_other_farmer_cannot_see_or_touch_the_request(self):
        url = f"/api/v1/consultations/{self.request_row.id}/"
        self.assertEqual(self.other_client.get(url).status_code, 404)
        self.assertEqual(
            self.other_client.patch(url, {"topic": "Changed"}, format="json").status_code, 404
        )
        self.assertEqual(self.other_client.delete(url).status_code, 404)
        self.assertEqual(self.other_client.post(f"{url}cancel/").status_code, 404)
        self.request_row.refresh_from_db()
        self.assertEqual(self.request_row.status, ConsultationRequest.Status.REQUESTED)

    def test_staff_queue_endpoint_is_staff_only(self):
        res = self.farmer_client.get("/api/v1/consultations/all/")
        self.assertEqual(res.status_code, 403)
        res = self.staff_client.get("/api/v1/consultations/all/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 1)

    def test_status_note_and_owner_are_returned(self):
        res = self.farmer_client.get(f"/api/v1/consultations/{self.request_row.id}/")
        self.assertEqual(res.data["status_note"], STATUS_NOTE)
        self.assertEqual(
            res.data["status_note"],
            "Requests are reviewed by the AgriSathi team; acceptance is not guaranteed.",
        )
        self.assertTrue(res.data["is_open"])


class CreateValidationTests(ConsultationBaseTest):
    def test_create_persists_and_defaults_to_requested(self):
        res = self.farmer_client.post("/api/v1/consultations/", self.payload(), format="json")
        self.assertEqual(res.status_code, 201, res.data)
        row = ConsultationRequest.objects.get(pk=res.data["id"])
        self.assertEqual(row.farmer, self.farmer)
        self.assertEqual(row.status, ConsultationRequest.Status.REQUESTED)
        self.assertEqual(row.assigned_expert, "")

    def test_past_preferred_date_rejected(self):
        res = self.farmer_client.post(
            "/api/v1/consultations/",
            self.payload(preferred_date=(timezone.localdate() - timedelta(days=1)).isoformat()),
            format="json",
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("preferred_date", res.data["error"]["errors"])

    def test_thin_description_rejected(self):
        res = self.farmer_client.post(
            "/api/v1/consultations/", self.payload(description="help"), format="json"
        )
        self.assertEqual(res.status_code, 400)

    def test_farmer_cannot_set_status_or_expert_fields(self):
        res = self.farmer_client.post(
            "/api/v1/consultations/",
            self.payload(status="scheduled", assigned_expert="Dr Nobody",
                         expert_feedback="Already written!"),
            format="json",
        )
        self.assertEqual(res.status_code, 201, res.data)
        row = ConsultationRequest.objects.get(pk=res.data["id"])
        self.assertEqual(row.status, ConsultationRequest.Status.REQUESTED)
        self.assertEqual(row.assigned_expert, "")
        self.assertEqual(row.expert_feedback, "")

    def test_invalid_slot_and_contact_preference_rejected(self):
        res = self.farmer_client.post(
            "/api/v1/consultations/", self.payload(slot="midnight"), format="json"
        )
        self.assertEqual(res.status_code, 400)
        res = self.farmer_client.post(
            "/api/v1/consultations/", self.payload(contact_preference="carrier-pigeon"),
            format="json",
        )
        self.assertEqual(res.status_code, 400)


class StatusFlowTests(ConsultationBaseTest):
    def test_staff_can_walk_the_happy_path_and_farmer_is_notified(self):
        url = f"/api/v1/consultations/{self.request_row.id}/"
        res = self.staff_client.patch(
            url, {"status": "assigned", "assigned_expert": "AgriSathi review desk"}, format="json"
        )
        self.assertEqual(res.status_code, 200, res.data)
        res = self.staff_client.patch(
            url, {"status": "scheduled", "preferred_date": self.open_date}, format="json"
        )
        self.assertEqual(res.status_code, 200, res.data)
        res = self.staff_client.patch(
            url, {"status": "completed", "expert_feedback": "Send a leaf sample; likely zinc."},
            format="json",
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], "completed")
        self.assertFalse(res.data["is_open"])

        self.assertTrue(
            Notification.objects.filter(user=self.farmer, title__icontains="Consultation update").count() >= 3
        )

    def test_illegal_transitions_rejected(self):
        url = f"/api/v1/consultations/{self.request_row.id}/"
        res = self.staff_client.patch(url, {"status": "completed"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("status", res.data["error"]["errors"])

        res = self.staff_client.patch(url, {"status": "scheduled"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_reject_allowed_from_requested_and_assigned_only(self):
        url = f"/api/v1/consultations/{self.request_row.id}/"
        res = self.staff_client.patch(url, {"status": "rejected"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.request_row.refresh_from_db()
        self.assertEqual(self.request_row.status, ConsultationRequest.Status.REJECTED)

        second = ConsultationRequest.objects.create(
            farmer=self.farmer, topic="Sugarcane shoot fly",
            description="Dead hearts appearing in the replanted block.",
            preferred_date=timezone.localdate() + timedelta(days=4),
        )
        self.staff_client.patch(f"/api/v1/consultations/{second.id}/", {"status": "assigned"},
                                format="json")
        res = self.staff_client.patch(
            f"/api/v1/consultations/{second.id}/", {"status": "rejected"}, format="json"
        )
        self.assertEqual(res.status_code, 200)

        third = ConsultationRequest.objects.create(
            farmer=self.farmer, topic="Rice nursery damping off",
            description="Seedlings collapsing in the nursery bed after heavy rain.",
            preferred_date=timezone.localdate() + timedelta(days=6),
        )
        for status_value in ("assigned", "scheduled", "completed"):
            self.staff_client.patch(
                f"/api/v1/consultations/{third.id}/", {"status": status_value}, format="json"
            )
        res = self.staff_client.patch(
            f"/api/v1/consultations/{third.id}/", {"status": "rejected"}, format="json"
        )
        self.assertEqual(res.status_code, 400)

    def test_farmer_can_cancel_while_open(self):
        res = self.farmer_client.post(f"/api/v1/consultations/{self.request_row.id}/cancel/",
                                      {"reason": "Handled locally."}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.request_row.refresh_from_db()
        self.assertEqual(self.request_row.status, ConsultationRequest.Status.CANCELLED)
        self.assertEqual(self.request_row.farmer_notes, "Handled locally.")
        self.assertTrue(
            Notification.objects.filter(user=self.farmer, title__icontains="cancelled").exists()
        )

    def test_cannot_cancel_a_closed_request(self):
        self.request_row.status = ConsultationRequest.Status.COMPLETED
        self.request_row.save()
        res = self.farmer_client.post(f"/api/v1/consultations/{self.request_row.id}/cancel/")
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.data["success"])

    def test_delete_blocked_for_scheduled_and_completed(self):
        url = f"/api/v1/consultations/{self.request_row.id}/"
        res = self.farmer_client.delete(url)
        self.assertEqual(res.status_code, 204)
        self.assertFalse(ConsultationRequest.objects.filter(pk=self.request_row.pk).exists())

        second = ConsultationRequest.objects.create(
            farmer=self.farmer, topic="Storage of seed paddy",
            description="Want advice on drying and storing seed for the next season.",
            preferred_date=timezone.localdate() + timedelta(days=2),
            status=ConsultationRequest.Status.SCHEDULED,
        )
        res = self.farmer_client.delete(f"/api/v1/consultations/{second.id}/")
        self.assertEqual(res.status_code, 400)
        self.assertTrue(ConsultationRequest.objects.filter(pk=second.pk).exists())

    def test_staff_filters_on_queue(self):
        ConsultationRequest.objects.create(
            farmer=self.other_farmer, topic="Wheat lodging",
            description="Lodging after the wind on the irrigated block.",
            preferred_date=timezone.localdate() + timedelta(days=1),
            status=ConsultationRequest.Status.SCHEDULED,
        )
        res = self.staff_client.get("/api/v1/consultations/all/?status=scheduled")
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["topic"], "Wheat lodging")
        res = self.staff_client.get(f"/api/v1/consultations/all/?farmer={self.farmer.id}")
        self.assertEqual(res.data["count"], 1)


class ExpertBaseTest(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = User.objects.create_user("efarmer", "ef@example.com", "StrongPass!234")
        self.expert = User.objects.create_user("expert1", "e1@example.com", "StrongPass!234")
        self.pending_expert = User.objects.create_user("expert2", "e2@example.com",
                                                       "StrongPass!234")
        grant_role(self.expert, Role.EXPERT)
        grant_role(self.pending_expert, Role.EXPERT, is_approved=False)
        self.farmer_client = self.auth(self.farmer)
        self.expert_client = self.auth(self.expert)
        self.pending_client = self.auth(self.pending_expert)
        self.anon = APIClient()
        self.future = (timezone.localdate() + timedelta(days=5)).isoformat()

    @staticmethod
    def auth(user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def consultation(self, **overrides):
        defaults = {
            "farmer": self.farmer,
            "topic": "Cotton leaf spot",
            "description": "Dark spots spreading after rain across two acres.",
            "preferred_date": timezone.localdate() + timedelta(days=4),
        }
        defaults.update(overrides)
        return ConsultationRequest.objects.create(**defaults)


class ExpertProfileTests(ExpertBaseTest):
    def test_only_approved_experts_have_a_profile(self):
        self.assertEqual(self.farmer_client.get("/api/v1/expert-profile/").status_code, 403)
        self.assertEqual(self.pending_client.get("/api/v1/expert-profile/").status_code, 403)

        res = self.expert_client.get("/api/v1/expert-profile/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["is_accepting_requests"])
        self.assertEqual(res.data["max_open_requests"], 10)
        self.assertEqual(res.data["open_request_count"], 0)
        self.assertTrue(res.data["has_capacity"])
        self.assertTrue(ExpertProfile.objects.filter(user=self.expert).exists())

    def test_expert_updates_the_directory_profile(self):
        res = self.expert_client.patch("/api/v1/expert-profile/", {
            "headline": "Cotton agronomy, 12 years",
            "bio": "I work with rain-fed cotton growers on soil health and pest scouting.",
            "expertise": "cotton, soil health, irrigation",
            "languages": "English, Hindi, Gujarati",
            "years_experience": 12,
            "max_open_requests": 2,
            "is_accepting_requests": False,
        }, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["expertise_list"],
                         ["cotton", "soil health", "irrigation"])
        self.assertEqual(res.data["display_name"], "expert1")
        profile = ExpertProfile.objects.get(user=self.expert)
        self.assertEqual(profile.years_experience, 12)
        self.assertFalse(profile.has_capacity)

    def test_capacity_uses_open_assigned_requests(self):
        profile = ExpertProfile.objects.create(user=self.expert, max_open_requests=1)
        self.assertTrue(profile.has_capacity)
        self.consultation(assigned_to=self.expert,
                          status=ConsultationRequest.Status.ASSIGNED)
        res = self.expert_client.get("/api/v1/expert-profile/")
        self.assertEqual(res.data["open_request_count"], 1)
        self.assertFalse(res.data["has_capacity"])

        profile.is_accepting_requests = True
        profile.save(update_fields=["is_accepting_requests", "updated_at"])
        self.assertFalse(profile.has_capacity)


class ExpertAvailabilityTests(ExpertBaseTest):
    def window(self, **overrides):
        payload = {"weekday": 0, "start_time": "09:00", "end_time": "12:00",
                   **overrides}
        return self.expert_client.post("/api/v1/expert-availability/", payload,
                                       format="json")

    def test_only_approved_experts_manage_windows(self):
        self.assertEqual(self.farmer_client.get(
            "/api/v1/expert-availability/").status_code, 403)
        self.assertEqual(self.pending_client.get(
            "/api/v1/expert-availability/").status_code, 403)
        self.assertEqual(self.expert_client.get(
            "/api/v1/expert-availability/").status_code, 200)

    def test_create_window_with_display_labels(self):
        res = self.window()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["weekday_display"], "Monday")
        self.assertEqual(ExpertAvailability.objects.get().expert, self.expert)

    def test_end_before_start_and_overlaps_are_rejected(self):
        backwards = self.window(start_time="12:00", end_time="09:00")
        self.assertEqual(backwards.status_code, 400, backwards.data)
        self.assertIn("end_time", backwards.data["error"]["errors"])

        self.assertEqual(self.window().status_code, 201)
        overlap = self.window(start_time="11:00", end_time="13:00")
        self.assertEqual(overlap.status_code, 400, overlap.data)
        self.assertIn("start_time", overlap.data["error"]["errors"])

        adjacent = self.window(start_time="12:00", end_time="14:00")
        self.assertEqual(adjacent.status_code, 201, adjacent.data)
        other_day = self.window(weekday=2)
        self.assertEqual(other_day.status_code, 201, other_day.data)
        self.assertEqual(ExpertAvailability.objects.count(), 3)

    def test_windows_are_private_to_their_expert(self):
        other_expert = User.objects.create_user("expert3", "e3@example.com",
                                                "StrongPass!234")
        grant_role(other_expert, Role.EXPERT)
        other_client = self.auth(other_expert)
        mine = self.window().data
        self.assertEqual(other_client.get(
            "/api/v1/expert-availability/").data["count"], 0)
        url = f"/api/v1/expert-availability/{mine['id']}/"
        self.assertEqual(other_client.get(url).status_code, 404)
        self.assertEqual(other_client.patch(
            url, {"end_time": "18:00"}, format="json").status_code, 404)
        self.assertEqual(other_client.delete(url).status_code, 404)

    def test_update_and_delete_own_window(self):
        window = self.window().data
        url = f"/api/v1/expert-availability/{window['id']}/"
        res = self.expert_client.patch(url, {"end_time": "13:30"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["end_time"], "13:30:00")
        self.assertEqual(self.expert_client.delete(url).status_code, 204)
        self.assertFalse(ExpertAvailability.objects.exists())


class ExpertDirectoryTests(ExpertBaseTest):
    def setUp(self):
        super().setUp()
        ExpertProfile.objects.create(
            user=self.expert, headline="Cotton agronomy and soil health",
            bio="Twelve years advising rain-fed growers in Gujarat.",
            expertise="cotton, soil health", languages="English, Gujarati",
            years_experience=12, max_open_requests=3,
        )
        ExpertAvailability.objects.create(
            expert=self.expert, weekday=0, start_time="09:00", end_time="12:00")
        ExpertAvailability.objects.create(
            expert=self.expert, weekday=1, start_time="09:00", end_time="12:00",
            is_active=False)

    def test_requires_authentication(self):
        self.assertEqual(self.anon.get("/api/v1/experts/").status_code, 401)

    def test_only_approved_experts_are_listed(self):
        ExpertProfile.objects.create(
            user=self.pending_expert, headline="Pending verification")
        res = self.farmer_client.get("/api/v1/experts/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["count"], 1)
        row = res.data["results"][0]
        self.assertEqual(row["username"], "expert1")
        self.assertEqual(len(row["availability"]), 1)  # inactive window hidden
        self.assertEqual(row["availability"][0]["weekday"], 0)
        self.assertTrue(row["has_capacity"])
        self.assertNotIn("e1@example.com", str(res.data))

        hidden = ExpertProfile.objects.get(user=self.pending_expert)
        self.assertEqual(self.farmer_client.get(
            f"/api/v1/experts/{hidden.id}/").status_code, 404)

    def test_search_and_accepting_filter(self):
        found = self.farmer_client.get("/api/v1/experts/?search=cotton")
        self.assertEqual(found.data["count"], 1)
        missing = self.farmer_client.get("/api/v1/experts/?search=sugarcane")
        self.assertEqual(missing.data["count"], 0)

        profile = ExpertProfile.objects.get(user=self.expert)
        profile.is_accepting_requests = False
        profile.save(update_fields=["is_accepting_requests", "updated_at"])
        self.assertEqual(self.farmer_client.get(
            "/api/v1/experts/?available=1").data["count"], 0)
        self.assertEqual(self.farmer_client.get(
            "/api/v1/experts/?search=soil").data["count"], 1)


class ExpertClaimTests(ExpertBaseTest):
    def test_farmers_cannot_use_the_expert_queue(self):
        self.assertEqual(self.farmer_client.get(
            "/api/v1/consultations/queue/").status_code, 403)
        self.assertEqual(self.pending_client.get(
            "/api/v1/consultations/queue/").status_code, 403)

    def test_queue_lists_unclaimed_and_own_requests_only(self):
        unclaimed = self.consultation()
        other_expert = User.objects.create_user("expert4", "e4@example.com",
                                                "StrongPass!234")
        grant_role(other_expert, Role.EXPERT)
        theirs = self.consultation(assigned_to=other_expert,
                                   status=ConsultationRequest.Status.ASSIGNED)
        closed = self.consultation(status=ConsultationRequest.Status.COMPLETED)

        res = self.expert_client.get("/api/v1/consultations/queue/")
        self.assertEqual(res.status_code, 200, res.data)
        ids = [row["id"] for row in res.data["results"]]
        self.assertIn(unclaimed.id, ids)
        self.assertNotIn(theirs.id, ids)
        self.assertNotIn(closed.id, ids)

    def test_claim_then_respond_delivers_feedback(self):
        row = self.consultation()
        claim = self.expert_client.post(
            f"/api/v1/consultations/{row.id}/claim/", {}, format="json")
        self.assertEqual(claim.status_code, 200, claim.data)
        self.assertEqual(claim.data["status"], "assigned")
        row.refresh_from_db()
        self.assertEqual(row.assigned_to, self.expert)

        other = User.objects.create_user("expert5", "e5@example.com", "StrongPass!234")
        grant_role(other, Role.EXPERT)
        blocked = self.auth(other).post(
            f"/api/v1/consultations/{row.id}/claim/", {}, format="json")
        self.assertEqual(blocked.status_code, 400, blocked.data)

        response = self.expert_client.post(f"/api/v1/consultations/{row.id}/respond/", {
            "feedback": "Scout the lower leaves early and apply a copper-based spray.",
            "status": "completed",
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "completed")
        self.assertIn("copper-based", response.data["expert_feedback"])

        farmer_view = self.farmer_client.get(f"/api/v1/consultations/{row.id}/")
        self.assertEqual(farmer_view.data["expert_feedback"],
                         "Scout the lower leaves early and apply a copper-based spray.")

    def test_responding_requires_a_claim_or_staff(self):
        row = self.consultation()
        res = self.expert_client.post(f"/api/v1/consultations/{row.id}/respond/", {
            "feedback": "This is long enough to pass the validation rule.",
        }, format="json")
        self.assertEqual(res.status_code, 403, res.data)

    def test_capacity_stops_new_claims(self):
        ExpertProfile.objects.create(user=self.expert, max_open_requests=1)
        self.consultation(assigned_to=self.expert,
                          status=ConsultationRequest.Status.ASSIGNED)
        unclaimed = self.consultation(topic="Wheat rust", description=(
            "Orange pustules on the upper leaves after humid weather."))
        res = self.expert_client.post(
            f"/api/v1/consultations/{unclaimed.id}/claim/", {}, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("not taking new consultations", res.data["error"]["message"])
        unclaimed.refresh_from_db()
        self.assertIsNone(unclaimed.assigned_to)


class ConsultationAttachmentTests(ExpertBaseTest):
    def setUp(self):
        super().setUp()
        self.media_root = tempfile.mkdtemp(prefix="agrisathi-test-media-")
        self.addCleanup(shutil.rmtree, self.media_root, True)
        self.settings_override = override_settings(MEDIA_ROOT=self.media_root)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

    def payload(self, attachment):
        return {
            "topic": "Leaf spot on cotton",
            "description": "Dark spots spreading after rain in two acres.",
            "preferred_date": self.future,
            "slot": "morning",
            "contact_preference": "in_app",
            "attachment": attachment,
        }

    def test_pdf_attachment_is_stored_and_named(self):
        res = self.farmer_client.post("/api/v1/consultations/", self.payload(
            SimpleUploadedFile("leaf.pdf", b"%PDF-1.4 test", content_type="application/pdf")
        ), format="multipart")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["attachment_name"], "leaf.pdf")
        row = ConsultationRequest.objects.get(pk=res.data["id"])
        self.assertTrue(row.attachment.name.endswith("leaf.pdf"))
        self.assertTrue(row.attachment.storage.exists(row.attachment.name))

    def test_unsupported_extension_is_rejected(self):
        res = self.farmer_client.post("/api/v1/consultations/", self.payload(
            SimpleUploadedFile("malware.exe", b"MZ", content_type="application/octet-stream")
        ), format="multipart")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("attachment", res.data["error"]["errors"])
        self.assertFalse(ConsultationRequest.objects.exists())

    def test_oversized_attachment_is_rejected(self):
        with patch("consultations.serializers.MAX_ATTACHMENT_BYTES", 10):
            res = self.farmer_client.post("/api/v1/consultations/", self.payload(
                SimpleUploadedFile("leaf.jpg", b"x" * 11, content_type="image/jpeg")
            ), format="multipart")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertIn("attachment", res.data["error"]["errors"])
        self.assertFalse(ConsultationRequest.objects.exists())
