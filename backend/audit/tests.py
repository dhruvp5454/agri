"""Tests for the platform activity trail.

Two things are asserted everywhere: an administrator can see what happened, and nobody who is
not an administrator can see it at all - including by changing a URL or a query string.
"""
from __future__ import annotations

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role
from accounts.services import create_account, grant_role, revoke_role
from audit.models import AuditEvent
from audit.services import admin_log, record, scrub, summary
from core.factories import auth_client, make_user


class FakeRequest:
    def __init__(self, ip="203.0.113.9"):
        self.META = {"REMOTE_ADDR": ip}


class ScrubTests(TestCase):
    def test_secrets_never_enter_the_trail(self):
        clean = scrub({"password": "hunter2", "access": "jwt", "role": "expert"})
        self.assertEqual(clean["password"], "[redacted]")
        self.assertEqual(clean["access"], "[redacted]")
        self.assertEqual(clean["role"], "expert")

    def test_private_words_are_not_stored(self):
        clean = scrub({"message": "a farmer's whole conversation", "reply": "text"})
        self.assertEqual(clean["message"], "[redacted]")
        self.assertEqual(clean["reply"], "[redacted]")

    def test_long_values_are_truncated(self):
        clean = scrub({"note": "x" * 400})
        self.assertEqual(len(clean["note"]), 120)

    def test_bounded_key_count(self):
        clean = scrub({f"field_{i}": i for i in range(40)})
        self.assertLessEqual(len(clean), 8)

    def test_non_dict_detail_becomes_empty(self):
        self.assertEqual(scrub(["a", "b"]), {})
        self.assertEqual(scrub(None), {})


class RecordTests(TestCase):
    def test_records_actor_and_workspace(self):
        farmer = create_account("trail_farmer", "f@example.com", "TestPass!234", role=Role.FARMER)
        event = record(AuditEvent.Action.LOGIN, actor=farmer, request=FakeRequest())
        self.assertIsNotNone(event.pk)
        self.assertEqual(event.actor_label, "trail_farmer")
        self.assertEqual(event.workspace, Role.FARMER)

    def test_anonymous_event_keeps_no_actor(self):
        event = record(AuditEvent.Action.LOGIN_FAILED, detail={"attempted": "nobody"})
        self.assertIsNone(event.actor)
        self.assertEqual(event.actor_label, "")

    def test_origin_is_never_stored_plain(self):
        event = record(AuditEvent.Action.LOGIN, actor=make_user("origin_user"), request=FakeRequest())
        self.assertNotIn("203.0.113.9", str(event.__dict__))
        self.assertEqual(len(event.origin_hash), 16)

    def test_same_origin_hashes_the_same(self):
        a = AuditEvent.hash_origin("203.0.113.9")
        b = AuditEvent.hash_origin("203.0.113.9")
        self.assertEqual(a, b)
        self.assertNotEqual(a, AuditEvent.hash_origin("198.51.100.4"))

    def test_empty_origin_hashes_empty(self):
        self.assertEqual(AuditEvent.hash_origin(""), "")

    def test_record_never_raises(self):
        class Exploding:
            pk = 1

            @property
            def username(self):
                raise RuntimeError("boom")

        self.assertIsNone(record(AuditEvent.Action.LOGIN, actor=Exploding()))


class AuthTrailTests(TestCase):
    def test_successful_login_is_recorded(self):
        make_user(username="login_ok", password="TestPass!234")
        client = APIClient()
        response = client.post(
            "/api/v1/auth/login/", {"username": "login_ok", "password": "TestPass!234"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        event = AuditEvent.objects.filter(action=AuditEvent.Action.LOGIN).first()
        self.assertIsNotNone(event)
        self.assertEqual(event.actor_label, "login_ok")

    def test_failed_login_is_recorded_without_a_password(self):
        make_user(username="login_bad", password="TestPass!234")
        client = APIClient()
        client.post(
            "/api/v1/auth/login/", {"username": "login_bad", "password": "wrong"}, format="json"
        )
        event = AuditEvent.objects.filter(action=AuditEvent.Action.LOGIN_FAILED).first()
        self.assertIsNotNone(event)
        self.assertEqual(event.detail["attempted"], "login_bad")
        self.assertNotIn("wrong", str(event.detail))

    def test_logout_is_recorded(self):
        client = auth_client(make_user(username="logout_user"))
        response = client.post("/api/v1/auth/logout/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            AuditEvent.objects.filter(
                action=AuditEvent.Action.LOGOUT, actor_label="logout_user"
            ).exists()
        )

    def test_registration_is_recorded(self):
        client = APIClient()
        response = client.post(
            "/api/v1/auth/register/",
            {
                "username": "new_trail_user",
                "email": "n@example.com",
                "password": "TestPass!234",
                "password_confirm": "TestPass!234",
                "role": "buyer",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        event = AuditEvent.objects.filter(action=AuditEvent.Action.REGISTER).first()
        self.assertIsNotNone(event)
        self.assertEqual(event.detail["role"], "buyer")


class WorkspaceTrailTests(TestCase):
    def setUp(self):
        self.farmer = create_account("switch_farmer", "s@example.com", "TestPass!234")

    def test_allowed_switch_is_recorded(self):
        grant_role(self.farmer, Role.BUYER)
        client = auth_client(self.farmer)
        response = client.post("/api/v1/auth/workspace/", {"role": "buyer"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            AuditEvent.objects.filter(
                action=AuditEvent.Action.WORKSPACE_SWITCH, actor_label="switch_farmer"
            ).exists()
        )

    def test_refused_admin_switch_is_recorded_as_denied(self):
        client = auth_client(self.farmer)
        response = client.post("/api/v1/auth/workspace/", {"role": "admin"}, format="json")
        self.assertEqual(response.status_code, 403)
        event = AuditEvent.objects.filter(action=AuditEvent.Action.WORKSPACE_DENIED).first()
        self.assertIsNotNone(event)
        self.assertEqual(event.detail["asked"], "admin")

    def test_grant_and_revoke_are_recorded(self):
        target = create_account("grant_target", "g@example.com", "TestPass!234")
        admin = create_account("grant_admin", "ga@example.com", "TestPass!234", role=Role.ADMIN)
        grant_role(target, Role.EXPERT, granted_by=admin, note="MSc agronomy certificate")
        revoke_role(target, Role.EXPERT, revoked_by=admin)
        granted = AuditEvent.objects.filter(action=AuditEvent.Action.ROLE_GRANTED).first()
        revoked = AuditEvent.objects.filter(action=AuditEvent.Action.ROLE_REVOKED).first()
        self.assertEqual(granted.target_label, "grant_target")
        self.assertEqual(granted.actor_label, "grant_admin")
        self.assertEqual(granted.detail["role"], "expert")
        self.assertEqual(revoked.detail["role"], "expert")


class AuditApiAccessTests(TestCase):
    def setUp(self):
        self.admin = create_account("audit_admin", "a@example.com", "TestPass!234", role=Role.ADMIN)
        self.farmer = create_account("audit_farmer", "af@example.com", "TestPass!234")
        record(AuditEvent.Action.LOGIN, actor=self.farmer)

    def client_for(self, user):
        return auth_client(user)

    def test_admin_reads_the_trail(self):
        client = self.client_for(User.objects.get(username="audit_admin"))
        response = client.get("/api/v1/audit/events/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("results", response.data)

    def test_farmer_is_refused_the_trail(self):
        client = auth_client(User.objects.get(username="audit_farmer"))
        response = client.get("/api/v1/audit/events/")
        self.assertEqual(response.status_code, 403)

    def test_anonymous_is_refused_the_trail(self):
        response = APIClient().get("/api/v1/audit/events/")
        self.assertIn(response.status_code, (401, 403))

    def test_summary_and_actions_are_admin_only(self):
        farmer = auth_client(User.objects.get(username="audit_farmer"))
        for url in ("/api/v1/audit/summary/", "/api/v1/audit/actions/", "/api/v1/audit/admin-log/"):
            self.assertEqual(farmer.get(url).status_code, 403, url)

    def test_origin_hash_is_never_serialised(self):
        client = self.client_for(User.objects.get(username="audit_admin"))
        response = client.get("/api/v1/audit/events/")
        for row in response.data["results"]:
            self.assertNotIn("origin_hash", row)


class AuditFilterTests(TestCase):
    def setUp(self):
        self.admin = create_account("filter_admin", "fa@example.com", "TestPass!234", role=Role.ADMIN)
        self.farmer = create_account("filter_farmer", "ff@example.com", "TestPass!234")
        record(AuditEvent.Action.LOGIN, actor=self.farmer)
        record(AuditEvent.Action.LOGIN_FAILED, detail={"attempted": "probe"})
        record(AuditEvent.Action.WORKSPACE_DENIED, actor=self.farmer, detail={"asked": "admin"})
        self.client = auth_client(User.objects.get(username="filter_admin"))

    def test_filter_by_action(self):
        response = self.client.get("/api/v1/audit/events/?action=login_failed")
        self.assertEqual(response.data["count"], 1)

    def test_filter_by_workspace(self):
        response = self.client.get("/api/v1/audit/events/?workspace=farmer")
        labels = {row["actor_name"] for row in response.data["results"]}
        self.assertIn("filter_farmer", labels)
        self.assertNotIn("filter_admin", labels)

    def test_filter_by_search(self):
        response = self.client.get("/api/v1/audit/events/?search=filter_farmer")
        self.assertGreaterEqual(response.data["count"], 1)
        for row in response.data["results"]:
            self.assertIn("filter_farmer", str(row["actor_name"]) + str(row["target_name"]))

    def test_filter_by_days_window(self):
        response = self.client.get("/api/v1/audit/events/?days=1")
        self.assertGreaterEqual(response.data["count"], 3)

    def test_actions_endpoint_lists_real_choices(self):
        response = self.client.get("/api/v1/audit/actions/")
        values = {item["value"] for item in response.data["actions"]}
        self.assertIn("login", values)
        self.assertIn("role_granted", values)
        self.assertEqual(len(response.data["workspaces"]), len(Role))

    def test_summary_counts_what_happened(self):
        data = self.client.get("/api/v1/audit/summary/?days=30").data
        self.assertEqual(data["failed_sign_ins"], 1)
        self.assertEqual(data["workspace_denied"], 1)
        self.assertGreaterEqual(data["events"], 3)
        self.assertIsNotNone(data["last_event_at"])


class SummaryShapeTests(TestCase):
    def test_report_exports_counts_the_trail_not_report_runs(self):
        farmer = create_account("sum_export", "se@example.com", "TestPass!234")
        record(AuditEvent.Action.REPORT_EXPORTED, actor=farmer)
        self.assertEqual(summary(days=7)["report_exports"], 1)

    def test_privileged_actions_total_grants_revokes_and_denials(self):
        farmer = create_account("sum_farmer", "sf@example.com", "TestPass!234")
        record(AuditEvent.Action.WORKSPACE_DENIED, actor=farmer)
        grant_role(farmer, Role.EXPERT)
        data = summary(days=7)
        self.assertGreaterEqual(data["privileged_actions"], 2)


class DjangoAdminLogTests(TestCase):
    def test_private_thread_content_is_withheld(self):
        from django.contrib.admin.models import ADDITION, LogEntry
        from django.contrib.contenttypes.models import ContentType
        from support.models import Ticket

        requester = create_account("log_farmer", "lf@example.com", "TestPass!234")
        staff = create_account("log_staff", "ls@example.com", "TestPass!234", role=Role.ADMIN)
        User.objects.filter(pk=staff.pk).update(is_staff=True)
        ticket = Ticket.objects.create(
            requester=requester, title="Truck not collected", description="Booked a tractor for Monday."
        )
        from support.models import TicketMessage

        message = TicketMessage.objects.create(
            ticket=ticket, author=requester, body="the driver never came and I lost the window"
        )
        LogEntry.objects.create(
            user=staff,
            content_type=ContentType.objects.get_for_model(TicketMessage),
            object_id=str(message.pk),
            object_repr=str(message)[:200],
            action_flag=ADDITION,
            change_message='[{"added": {"fields": [{"body": "the driver never came"}]}}]',
        )
        rows = admin_log(limit=10)
        self.assertTrue(rows)
        for row in rows:
            if row["model"] == "ticketmessage":
                self.assertEqual(row["change_message"], "[content withheld]")
                self.assertNotIn("never came", str(row))

    def test_catalogue_change_message_is_visible(self):
        from django.contrib.admin.models import CHANGE, LogEntry
        from django.contrib.contenttypes.models import ContentType
        from schemes.models import Scheme

        staff = create_account("log_staff2", "ls2@example.com", "TestPass!234", role=Role.ADMIN)
        User.objects.filter(pk=staff.pk).update(is_staff=True)
        scheme = Scheme.objects.create(
            name="Soil Card Subsidy",
            category="subsidy",
            ministry="Ministry of Agriculture",
            description="Sample text.",
            official_url="https://example.gov.in/soil-card",
            source_verified_on=timezone.now().date(),
        )
        LogEntry.objects.create(
            user=staff,
            content_type=ContentType.objects.get_for_model(Scheme),
            object_id=str(scheme.pk),
            object_repr=str(scheme)[:200],
            action_flag=CHANGE,
            change_message='[{"changed": {"fields": ["Budget"]}}]',
        )
        rows = [r for r in admin_log(limit=20) if r["model"] == "scheme"]
        self.assertTrue(rows)
        self.assertIn("Budget", rows[0]["change_message"])


class AuditIsNotEditableTests(TestCase):
    def test_django_admin_cannot_add_change_or_delete_events(self):
        from django.contrib import admin as django_admin
        from django.test import RequestFactory

        staff = create_account("immutable_admin", "ia@example.com", "TestPass!234", role=Role.ADMIN)
        User.objects.filter(pk=staff.pk).update(is_staff=True, is_superuser=True)
        model_admin = django_admin.site._registry[AuditEvent]
        request = RequestFactory().get("/")
        request.user = staff
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_change_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))
