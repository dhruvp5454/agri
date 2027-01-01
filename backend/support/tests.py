"""Support & disputes tests.

Three things every test here is really about:

* Django decides who sees the queue. A requester's queryset holds one ticket and nothing
  else, so somebody else's id is a 404, and an account outside the workspace that tries to
  assign or resolve gets a 403 whatever React rendered;
* a staff-only note never leaves the queue - not in the thread, and not in the message
  count a requester is shown;
* every number is this database's own rows: `code` is minted server-side, statuses move
  only along the declared graph, and `avg_resolution_hours` averages tickets that were
  genuinely resolved (0.0, with an honest hint, when none were).
"""
from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.test import APIClient

from accounts.models import Role
from accounts.services import grant_role, switch_workspace
from core.factories import auth_client, make_user
from farms.models import Farm
from notifications.models import Notification
from support import services
from support.dashboard import build
from support.models import Ticket, TicketMessage

TICKETS = "/api/v1/support/tickets/"
DASHBOARD = "/api/v1/dashboard/"
DESCRIPTION = "My onion order was billed twice and the app will not show the invoice."
METRIC_KEYS = ["open_tickets", "unassigned_tickets", "in_progress_tickets",
               "pending_user_tickets", "resolved_tickets", "urgent_tickets",
               "internal_notes", "messages_today", "avg_resolution_hours"]


def make_ticket(requester, **overrides):
    """A stored ticket, built directly so the tests are not diluted by notifications."""
    defaults = dict(
        requester=requester, title="Duplicate charge on my order",
        description=DESCRIPTION, category=Ticket.Category.ORDER,
        priority=Ticket.Priority.NORMAL, status=Ticket.Status.OPEN,
    )
    defaults.update(overrides)
    return Ticket.objects.create(**defaults)


def make_aged_ticket(requester, age, **overrides):
    """A ticket raised `age` ago, so a resolution duration can be asserted exactly."""
    ticket = make_ticket(requester, **overrides)
    ticket.created_at = timezone.now() - age  # auto_now_add only writes on insert
    ticket.save(update_fields=["created_at"])
    return ticket


def make_message(ticket, author, **overrides):
    defaults = dict(ticket=ticket, author=author, body="Any news on this?")
    defaults.update(overrides)
    return TicketMessage.objects.create(**defaults)


def make_farm(owner, **overrides):
    defaults = dict(owner=owner, name="Plot 14", location="Nasik", area=Decimal("2.500"))
    defaults.update(overrides)
    return Farm.objects.create(**defaults)


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def post(client, url, payload=None):
    return client.post(url, payload if payload is not None else {}, format="json")


def metrics_of(payload):
    return {item["key"]: item for item in payload["metrics"]}


def ids(rows):
    """A set of row ids - list assertions here never depend on timestamps matching."""
    return {row["id"] for row in rows["results"]}


class TicketCreateTests(TestCase):
    def setUp(self):
        cache.clear()  # keep DRF throttle counters out of the way between tests
        self.farmer = make_user("raise_farmer")
        self.buyer = make_user("raise_buyer")
        self.agent = make_user("raise_agent")
        self.admin = make_user("raise_admin", is_staff=True)
        grant_role(self.agent, Role.SUPPORT)
        switch_workspace(self.agent, Role.SUPPORT)
        self.farmer_client = client_for(self.farmer)
        self.buyer_client = client_for(self.buyer)
        self.agent_client = client_for(self.agent)
        self.admin_client = client_for(self.admin)

    def raise_ticket(self, client, **overrides):
        payload = {"title": "Invoice never arrived", "description": DESCRIPTION,
                   "category": Ticket.Category.PAYMENT}
        payload.update(overrides)
        return post(client, TICKETS, payload)

    def test_any_signed_in_user_can_raise_a_ticket_and_is_its_owner(self):
        response = self.buyer_client.post(TICKETS, {
            "title": "Booking window moved",
            "description": "My storage booking says Friday but the office told me Monday.",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        ticket = Ticket.objects.get(title="Booking window moved")
        self.assertEqual(ticket.requester, self.buyer)
        self.assertEqual(ticket.status, Ticket.Status.OPEN)
        self.assertEqual(ticket.priority, Ticket.Priority.NORMAL)
        self.assertEqual(ticket.category, Ticket.Category.GENERAL)  # model default
        self.assertEqual(ticket.channel, Ticket.Channel.WEB)
        self.assertIsNone(ticket.assignee)
        self.assertIsNone(ticket.first_response_at)
        self.assertIsNone(ticket.resolved_at)
        self.assertEqual(ticket.reference, "")
        self.assertEqual(response.data["message_count"], 0)
        self.assertEqual(response.data["requester_name"], "raise_buyer")
        self.assertEqual(response.data["requester_role"], "Farmer")  # the base workspace
        self.assertTrue(response.data["is_mine"])
        self.assertFalse(response.data["can_moderate"])
        self.assertIsNone(response.data["resolution_hours"])
        self.assertEqual(response.data["status_display"], "Open")
        self.assertEqual(response.data["assignee_name"], None)
        self.assertEqual(response.data["farm_name"], None)

    def test_code_is_generated_server_side_and_ignores_the_body(self):
        response = self.raise_ticket(self.farmer_client, code="AS-HACKED-")
        self.assertEqual(response.status_code, 201, response.data)
        ticket = Ticket.objects.get(pk=response.data["id"])
        self.assertNotEqual(ticket.code, "AS-HACKED-")
        self.assertTrue(ticket.code.startswith("AS-"))
        self.assertEqual(len(ticket.code), 11)
        self.assertEqual(response.data["code"], ticket.code)
        codes = {ticket.code}
        for _ in range(20):
            codes.add(make_ticket(self.farmer).code)
        self.assertEqual(len(codes), 21)  # unique, however fast they arrive

    def test_anonymous_may_not_raise_a_ticket(self):
        response = APIClient().post(TICKETS, {"title": "Hi", "description": DESCRIPTION},
                                    format="json")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(Ticket.objects.count(), 0)

    def test_description_has_a_floor_and_title_is_required(self):
        response = self.raise_ticket(self.farmer_client, description="Billed twice")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("description", response.data["error"]["errors"])
        for short in ("", " " * 40, "x" * 19):
            response = self.raise_ticket(self.farmer_client, description=short)
            self.assertEqual(response.status_code, 400, f"{short!r}: {response.data}")
        response = self.raise_ticket(self.farmer_client, title="   ")
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("title", response.data["error"]["errors"])
        response = self.raise_ticket(self.farmer_client, description="")
        self.assertEqual(Ticket.objects.count(), 0)

    def test_category_channel_and_priority_must_be_real_choices(self):
        for field, value in (("category", "lost_cargo"), ("channel", "carrier_pigeon"),
                             ("priority", "scream")):
            response = self.raise_ticket(self.farmer_client, **{field: value})
            self.assertEqual(response.status_code, 400, f"{field}: {response.data}")
            self.assertIn(field, response.data["error"]["errors"])

    def test_urgent_is_a_staff_only_claim(self):
        response = self.raise_ticket(self.farmer_client, priority=Ticket.Priority.URGENT)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("urgent", str(response.data["error"]["errors"]["priority"]))
        self.assertEqual(Ticket.objects.count(), 0)

        for allowed in ("low", "normal", "high"):
            response = self.raise_ticket(self.farmer_client, priority=allowed,
                                         title=f"Triage {allowed}")
            self.assertEqual(response.status_code, 201, f"{allowed}: {response.data}")

        response = post(self.agent_client, TICKETS, {
            "title": "Sprayer delivery blocked", "description": DESCRIPTION,
            "priority": Ticket.Priority.URGENT,
        })
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["priority_display"], "Urgent")
        # The service refuses it too, for anything that bypasses the endpoint.
        with self.assertRaises(ValidationError):
            services.create_ticket(requester=self.farmer, title="Pushy",
                                   description=DESCRIPTION, priority="urgent")

    def test_a_requester_cannot_set_status_assignee_or_timestamps(self):
        response = self.raise_ticket(
            self.farmer_client, status=Ticket.Status.RESOLVED, assignee=self.agent.id,
            resolved_at="2026-01-01T00:00:00Z", resolution="done", message_count=99,
            first_response_at="2026-01-01T00:00:00Z",
        )
        self.assertEqual(response.status_code, 201, response.data)
        ticket = Ticket.objects.get(pk=response.data["id"])
        self.assertEqual(ticket.status, Ticket.Status.OPEN)
        self.assertIsNone(ticket.assignee)
        self.assertIsNone(ticket.resolved_at)
        self.assertIsNone(ticket.first_response_at)
        self.assertEqual(ticket.resolution, "")

    def test_only_the_requester_s_own_farm_may_be_linked(self):
        mine = make_farm(self.farmer)
        theirs = make_farm(self.buyer)
        response = self.raise_ticket(self.farmer_client, farm=theirs.id)
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("farm", response.data["error"]["errors"])

        response = self.raise_ticket(self.farmer_client, farm=mine.id)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["farm_name"], "Plot 14")
        with self.assertRaises(ValidationError):
            services.create_ticket(requester=self.farmer, title="Foreign plot",
                                   description=DESCRIPTION, farm=theirs)

    def test_reference_and_channel_are_stored_as_written(self):
        response = self.raise_ticket(self.farmer_client, reference="ORD-9931",
                                     channel=Ticket.Channel.WHATSAPP)
        self.assertEqual(response.status_code, 201, response.data)
        ticket = Ticket.objects.get(pk=response.data["id"])
        self.assertEqual(ticket.reference, "ORD-9931")
        self.assertEqual(ticket.description, DESCRIPTION)
        self.assertEqual(response.data["channel_display"], "WhatsApp")
        self.assertEqual(response.data["category_display"], "Payment")


class QueueVisibilityTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer_a = make_user("vis_farmer_a")
        self.farmer_b = make_user("vis_farmer_b")
        self.agent = make_user("vis_agent")
        self.unverified = make_user("vis_pending")
        self.admin = make_user("vis_admin", is_staff=True)
        grant_role(self.agent, Role.SUPPORT)
        grant_role(self.unverified, Role.SUPPORT, is_approved=False)
        self.a_client = client_for(self.farmer_a)
        self.b_client = client_for(self.farmer_b)
        self.agent_client = client_for(self.agent)
        self.pending_client = client_for(self.unverified)
        self.admin_client = client_for(self.admin)
        self.theirs = make_ticket(self.farmer_b, title="Seeds never sprouted")
        self.mine = make_ticket(self.farmer_a)

    def test_a_requester_only_ever_has_their_own_rows_in_the_list(self):
        rows = self.a_client.get(TICKETS).data
        self.assertEqual(rows["count"], 1)
        self.assertEqual([row["code"] for row in rows["results"]], [self.mine.code])
        rows = self.b_client.get(TICKETS).data
        self.assertEqual(rows["count"], 1)
        self.assertEqual([row["title"] for row in rows["results"]], ["Seeds never sprouted"])

    def test_another_requester_s_ticket_is_invisible_not_merely_refused(self):
        stranger = client_for(make_user("stranger"))
        for client, label in ((self.a_client, "another farmer"), (stranger, "a stranger")):
            response = client.get(f"{TICKETS}{self.theirs.id}/")
            self.assertEqual(response.status_code, 404, f"{label}: {response.data}")

    def test_staff_and_administrators_see_the_whole_queue(self):
        self.assertEqual(self.agent_client.get(TICKETS).data["count"], 2)
        self.assertEqual(self.admin_client.get(TICKETS).data["count"], 2)
        # A granted-but-unverified support account is not staff: `has_role` counts approved
        # grants only, so it sees nothing it did not raise and cannot moderate anything.
        self.assertEqual(self.pending_client.get(TICKETS).data["count"], 0)
        response = post(self.pending_client, f"{TICKETS}{self.theirs.id}/assign/",
                        {"assignee": self.agent.id})
        self.assertEqual(response.status_code, 404, response.data)

    def test_the_queue_is_paged_in_the_project_envelope(self):
        extra = [make_ticket(self.farmer_a, title=f"Older {offset}") for offset in range(3)]
        self.theirs.save(update_fields=["updated_at"])  # touch it: it sorts first now
        rows = self.admin_client.get(TICKETS, {"page_size": 2}).data
        self.assertEqual(set(rows), {"count", "next", "previous", "results"})
        self.assertEqual(rows["count"], 5)
        self.assertEqual(rows["results"][0]["id"], self.theirs.id)
        self.assertTrue(rows["next"])

        seen = set()
        for page in (1, 2, 3):
            payload = self.admin_client.get(TICKETS, {"page_size": 2, "page": page}).data
            self.assertFalse(ids(payload) & seen)
            seen |= ids(payload)
        self.assertEqual(seen, {self.mine.id, self.theirs.id} | {row.id for row in extra})

    def test_filters_on_status_priority_category_and_mine(self):
        high = make_ticket(self.farmer_a, title="Tractor late", priority=Ticket.Priority.HIGH,
                           category=Ticket.Category.BOOKING, status=Ticket.Status.IN_PROGRESS,
                           assignee=self.agent)
        own = make_ticket(self.agent, title="My own billing problem",
                          category=Ticket.Category.PAYMENT)

        self.assertEqual(ids(self.agent_client.get(TICKETS, {"status": "open"}).data),
                         {self.mine.id, self.theirs.id, own.id})
        self.assertEqual(ids(self.agent_client.get(
            TICKETS, {"status": "open,in_progress"}).data),
            {self.mine.id, self.theirs.id, own.id, high.id})
        self.assertEqual(ids(self.agent_client.get(TICKETS, {"priority": "high"}).data),
                         {high.id})
        self.assertEqual(ids(self.agent_client.get(TICKETS, {"category": "booking"}).data),
                         {high.id})
        # On the queue page "mine" is what this agent is working, not what they raised.
        self.assertEqual(ids(self.agent_client.get(TICKETS, {"mine": "true"}).data), {high.id})
        # For a requester every row already is theirs, so the filter changes nothing.
        self.assertEqual(self.a_client.get(TICKETS, {"mine": "true"}).data["count"], 2)
        # No filter combination can smuggle somebody else's row out.
        broad = self.a_client.get(TICKETS, {"status": "open,in_progress,pending_user,"
                                                           "resolved,closed"}).data
        self.assertEqual(broad["count"], 2)
        self.assertEqual(self.a_client.get(TICKETS, {"priority": "high"}).data["count"], 1)

    def test_a_ticket_detail_is_readable_by_the_requester_assignee_staff_and_admin(self):
        assigned = make_ticket(self.farmer_a, status=Ticket.Status.IN_PROGRESS,
                               assignee=self.farmer_b)
        for client, label in ((self.a_client, "the requester"),
                              (self.b_client, "the assignee"),
                              (self.agent_client, "an agent"),
                              (self.admin_client, "an administrator")):
            response = client.get(f"{TICKETS}{assigned.id}/")
            self.assertEqual(response.status_code, 200, f"{label}: {response.data}")
        outsider = client_for(make_user("vis_outsider"))
        self.assertEqual(outsider.get(f"{TICKETS}{assigned.id}/").status_code, 404)
        self.assertEqual(APIClient().get(f"{TICKETS}{assigned.id}/").status_code, 401)

    def test_is_mine_and_can_moderate_track_the_caller_not_the_row(self):
        assigned = make_ticket(self.farmer_a, status=Ticket.Status.IN_PROGRESS,
                               assignee=self.agent)
        payload = self.a_client.get(f"{TICKETS}{assigned.id}/").data
        self.assertFalse(payload["can_moderate"])
        self.assertTrue(payload["is_mine"])
        payload = self.agent_client.get(f"{TICKETS}{assigned.id}/").data
        self.assertTrue(payload["can_moderate"])
        self.assertFalse(payload["is_mine"])  # working it is not the same as raising it
        self.assertTrue(self.admin_client.get(f"{TICKETS}{assigned.id}/").data["can_moderate"])

    def test_a_filed_ticket_cannot_be_edited_or_deleted_through_the_api(self):
        for client in (self.a_client, self.agent_client, self.admin_client):
            response = client.patch(f"{TICKETS}{self.mine.id}/",
                                    {"description": "Actually it was billed three times."},
                                    format="json")
            self.assertEqual(response.status_code, 405, response.data)
            self.assertEqual(client.delete(f"{TICKETS}{self.mine.id}/").status_code, 405)
        self.assertTrue(Ticket.objects.filter(pk=self.mine.pk).exists())


class ThreadTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("thread_farmer")
        self.agent = make_user("thread_agent")
        self.colleague = make_user("thread_colleague")
        self.admin = make_user("thread_admin", is_staff=True)
        for staff in (self.agent, self.colleague):
            grant_role(staff, Role.SUPPORT)
            switch_workspace(staff, Role.SUPPORT)
        self.farmer_client = client_for(self.farmer)
        self.agent_client = client_for(self.agent)
        self.colleague_client = client_for(self.colleague)
        self.admin_client = client_for(self.admin)
        self.ticket = make_ticket(self.farmer)
        self.messages = f"{TICKETS}{self.ticket.id}/messages/"

    def thread(self, client):
        return client.get(self.messages).data

    def test_both_sides_post_to_one_thread_that_reads_oldest_first(self):
        self.assertEqual(self.thread(self.farmer_client)["count"], 0)
        response = post(self.farmer_client, self.messages, {"body": "Still waiting here."})
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["author_name"], "thread_farmer")
        self.assertEqual(response.data["author_role"], "Farmer")
        self.assertFalse(response.data["is_internal"])
        self.assertEqual(response.data["ticket"], self.ticket.id)
        self.assertEqual(response.data["body"], "Still waiting here.")

        response = post(self.agent_client, self.messages,
                        {"body": "Refund is with the finance desk today."})
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["author_role"], "Support Staff")
        rows = self.thread(self.farmer_client)
        self.assertEqual([row["body"] for row in rows["results"]],
                         ["Still waiting here.", "Refund is with the finance desk today."])
        self.assertEqual(set(rows["results"][0]), {"id", "ticket", "author", "author_name",
                                                  "author_role", "is_internal", "body",
                                                  "created_at"})

    def test_an_internal_note_never_reaches_the_requester(self):
        make_message(self.ticket, self.agent, body="Supplier admitted the double bill.",
                     is_internal=True)
        make_message(self.ticket, self.agent, body="We will call you back tomorrow.")

        rows = self.thread(self.farmer_client)
        self.assertEqual(rows["count"], 1)
        self.assertEqual([row["body"] for row in rows["results"]],
                         ["We will call you back tomorrow."])
        self.assertNotIn("Supplier admitted", str(rows))
        self.assertNotIn("Supplier admitted",
                         str(self.farmer_client.get(f"{TICKETS}{self.ticket.id}/").data))
        self.assertNotIn("Supplier admitted",
                         str(self.farmer_client.get(TICKETS).data))

        queue_rows = self.thread(self.agent_client)
        self.assertEqual(queue_rows["count"], 2)
        self.assertEqual(sorted(row["is_internal"] for row in queue_rows["results"]),
                         [False, True])
        self.assertEqual(self.thread(self.colleague_client)["count"], 2)
        self.assertEqual(self.thread(self.admin_client)["count"], 2)

    def test_the_requester_s_message_count_excludes_internal_notes(self):
        make_message(self.ticket, self.agent, body="Only the queue can read this.",
                     is_internal=True)
        make_message(self.ticket, self.colleague, body="Flagged to the finance desk.")
        self.assertEqual(self.farmer_client.get(f"{TICKETS}{self.ticket.id}/").data
                         ["message_count"], 1)
        self.assertEqual(self.farmer_client.get(TICKETS).data["results"][0]["message_count"], 1)
        self.assertEqual(self.agent_client.get(f"{TICKETS}{self.ticket.id}/").data
                         ["message_count"], 2)

    def test_a_requester_cannot_write_an_internal_note(self):
        response = post(self.farmer_client, self.messages,
                        {"body": "Pretending to be staff.", "is_internal": True})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("is_internal", response.data["error"]["errors"])
        self.assertEqual(TicketMessage.objects.filter(ticket=self.ticket).count(), 0)
        # Even bypassing the endpoint, the service refuses to honour the claim.
        message = services.post_message(ticket_id=self.ticket.id, actor=self.farmer,
                                        body="Staff note by hand", internal=True)
        self.assertFalse(message.is_internal)

    def test_an_outsider_cannot_read_or_write_the_thread(self):
        outsider = client_for(make_user("thread_outsider"))
        self.assertEqual(outsider.get(self.messages).status_code, 404)
        self.assertEqual(post(outsider, self.messages, {"body": "Hello?"}).status_code, 404)
        self.assertEqual(APIClient().get(self.messages).status_code, 401)
        self.assertEqual(TicketMessage.objects.filter(ticket=self.ticket).count(), 0)

    def test_a_message_body_has_a_floor(self):
        for short in ("", "x", "   "):
            response = post(self.farmer_client, self.messages, {"body": short})
            self.assertEqual(response.status_code, 400, f"{short!r}: {response.data}")
            self.assertIn("body", response.data["error"]["errors"])
        self.assertEqual(TicketMessage.objects.count(), 0)
        self.assertEqual(post(self.farmer_client, self.messages).status_code, 400)


class TicketWorkflowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.farmer = make_user("flow_farmer")
        self.agent = make_user("flow_agent")
        self.colleague = make_user("flow_colleague")
        self.admin = make_user("flow_admin", is_staff=True)
        for staff in (self.agent, self.colleague):
            grant_role(staff, Role.SUPPORT)
        self.farmer_client = client_for(self.farmer)
        self.agent_client = client_for(self.agent)
        self.colleague_client = client_for(self.colleague)
        self.admin_client = client_for(self.admin)
        self.ticket = make_ticket(self.farmer)
        self.url = f"{TICKETS}{self.ticket.id}/"

    def act(self, client, name, payload=None):
        return post(client, f"{self.url}{name}/", payload)

    def refresh(self):
        self.ticket.refresh_from_db()
        return self.ticket

    def test_a_requester_may_not_assign_resolve_close_or_hold(self):
        for name, payload in (("assign", {"assignee": self.agent.id}),
                              ("resolve", {"resolution": "Refunded in full."}),
                              ("close", {"note": "Sorted."}),
                              ("waiting", {"note": "Send the invoice number"})):
            response = self.act(self.farmer_client, name, payload)
            self.assertEqual(response.status_code, 403, f"{name}: {response.data}")
            self.assertIn("support staff", response.data["error"]["message"])
        ticket = self.refresh()
        self.assertEqual(ticket.status, Ticket.Status.OPEN)
        self.assertIsNone(ticket.assignee)
        self.assertIsNone(ticket.first_response_at)
        self.assertEqual(ticket.messages.count(), 0)

    def test_assign_names_the_account_and_pulls_the_ticket_into_work(self):
        response = self.act(self.agent_client, "assign", {"assignee": self.colleague.id})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["assignee"], self.colleague.id)
        self.assertEqual(response.data["assignee_name"], "flow_colleague")
        self.assertEqual(response.data["status"], Ticket.Status.IN_PROGRESS)
        self.assertEqual(self.refresh().assignee, self.colleague)
        self.assertEqual(self.ticket.messages.count(), 0)
        # Both real parties are told; nobody is invented.
        self.assertEqual(Notification.objects.filter(user=self.colleague,
                                                     category="task").count(), 1)
        self.assertEqual(Notification.objects.filter(user=self.farmer,
                                                     category="task").count(), 1)
        self.assertIn("flow_agent",
                      Notification.objects.filter(user=self.farmer).first().message)

    def test_assign_needs_a_real_account(self):
        for bad in (None, "", "not-a-number", 999999):
            payload = {} if bad is None else {"assignee": bad}
            response = self.act(self.agent_client, "assign", payload)
            self.assertEqual(response.status_code, 400, f"{bad!r}: {response.data}")
            self.assertIn("assignee", response.data["error"]["errors"])
        self.assertIsNone(self.refresh().assignee)

    def test_assigning_yourself_invents_no_recipient_to_notify(self):
        response = self.act(self.agent_client, "assign", {"assignee": self.agent.id})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["assignee_name"], "flow_agent")
        self.assertEqual(Notification.objects.filter(user=self.agent).count(), 0)
        self.assertEqual(Notification.objects.filter(user=self.farmer).count(), 1)

    def test_the_first_staff_reply_stamps_first_response_at_only_once(self):
        started = timezone.now()
        response = self.act(self.agent_client, "respond",
                            {"message": "Looking at the payment log now."})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], Ticket.Status.IN_PROGRESS)
        self.assertIsNotNone(response.data["first_response_at"])
        stamped = self.refresh().first_response_at
        self.assertGreaterEqual(stamped, started)
        self.assertLessEqual(stamped, timezone.now())
        self.assertEqual(self.ticket.messages.filter(is_internal=False).count(), 1)

        self.act(self.agent_client, "respond", {"message": "Still with you on this."})
        self.assertEqual(self.refresh().first_response_at, stamped)
        self.assertEqual(self.ticket.messages.count(), 2)

    def test_an_internal_reply_is_not_a_response_the_requester_can_read(self):
        response = self.act(self.agent_client, "respond",
                            {"message": "Their account is already flagged for refund.",
                             "internal": True})
        self.assertEqual(response.status_code, 200, response.data)
        ticket = self.refresh()
        self.assertIsNone(ticket.first_response_at)  # nothing the requester could see
        self.assertEqual(ticket.status, Ticket.Status.IN_PROGRESS)
        self.assertTrue(ticket.messages.last().is_internal)
        self.assertEqual(self.farmer_client.get(TICKETS).data["results"][0]["message_count"], 0)
        self.assertEqual(self.farmer_client.get(f"{self.url}messages/").data["count"], 0)
        self.assertEqual(self.colleague_client.get(f"{self.url}messages/").data
                         ["results"][0]["body"], "Their account is already flagged for refund.")

    def test_a_requester_reply_bringsthe_ticket_back_into_work(self):
        self.act(self.agent_client, "respond", {"message": "Please send the invoice."})
        self.act(self.agent_client, "waiting", {"note": "We need the invoice number."})
        self.assertEqual(self.refresh().status, Ticket.Status.PENDING_USER)

        response = self.act(self.farmer_client, "respond", {"message": "It is INV-4471."})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], Ticket.Status.IN_PROGRESS)
        self.assertIsNone(self.refresh().assignee)
        # Unassigned, so the reply notifies nobody rather than guessing an audience.
        self.assertEqual(Notification.objects.filter(user=self.agent).count(), 0)

        self.act(self.agent_client, "assign", {"assignee": self.agent.id})
        self.act(self.farmer_client, "respond", {"message": "Attached it now."})
        self.assertEqual(Notification.objects.filter(user=self.agent,
                                                     category="task").count(), 1)

    def test_an_empty_reply_is_rejected(self):
        for key in ("message", "body", "note"):
            response = self.act(self.agent_client, "respond", {key: "   "})
            self.assertEqual(response.status_code, 400, f"{key}: {response.data}")
        self.assertEqual(self.ticket.messages.count(), 0)

    def test_resolve_demands_its_own_text_and_only_the_queue_can_give_it(self):
        self.act(self.agent_client, "respond", {"message": "Checking the ledger."})
        response = self.act(self.agent_client, "resolve", {"resolution": "   "})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("resolution", response.data["error"]["errors"])
        self.assertEqual(self.refresh().status, Ticket.Status.IN_PROGRESS)

        response = self.act(self.agent_client, "resolve",
                            {"resolution": "Refunded Rs 1,240 and the duplicate line is gone."})
        self.assertEqual(response.status_code, 200, response.data)
        ticket = self.refresh()
        self.assertEqual(ticket.status, Ticket.Status.RESOLVED)
        self.assertIsNotNone(ticket.resolved_at)
        self.assertIsNone(ticket.closed_at)
        self.assertEqual(ticket.resolution, "Refunded Rs 1,240 and the duplicate line is gone.")
        self.assertEqual(response.data["status_display"], "Resolved")
        self.assertEqual(Notification.objects.filter(user=self.farmer,
                                                     category="general").count(), 1)

    def test_resolution_hours_is_the_real_elapsed_time(self):
        ticket = make_ticket(self.farmer, title="Late delivery")
        ticket.created_at = timezone.now() - timedelta(hours=3, minutes=30)
        ticket.save(update_fields=["created_at"])
        url = f"{TICKETS}{ticket.id}/"
        post(self.agent_client, f"{url}respond/", {"message": "Tracking it now."})
        post(self.agent_client, f"{url}resolve/", {"resolution": "Delivered and credited."})
        ticket.refresh_from_db()
        self.assertAlmostEqual(ticket.resolution_hours, Decimal("3.50"), places=1)
        payload = self.farmer_client.get(url).data
        self.assertAlmostEqual(payload["resolution_hours"], 3.5, places=1)

    def test_resolve_is_refused_before_anybody_has_picked_the_ticket_up(self):
        response = self.act(self.admin_client, "resolve", {"resolution": "Sorted."})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("from 'open' to 'resolved'", str(response.data["error"]["errors"]))
        self.assertEqual(self.refresh().status, Ticket.Status.OPEN)

    def test_close_only_follows_resolve_and_keeps_its_note(self):
        self.act(self.agent_client, "respond", {"message": "On it."})
        response = self.act(self.agent_client, "close", {"note": "Sorted."})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("from 'in_progress' to 'closed'", str(response.data["error"]["errors"]))

        self.act(self.agent_client, "resolve", {"resolution": "Refunded in full."})
        response = self.act(self.colleague_client, "close",
                            {"note": "Duplicate line removed at source."})
        self.assertEqual(response.status_code, 200, response.data)
        ticket = self.refresh()
        self.assertEqual(ticket.status, Ticket.Status.CLOSED)
        self.assertIsNotNone(ticket.closed_at)
        self.assertEqual(ticket.closing_note, "Duplicate line removed at source.")
        # Rendered in Asia/Kolkata but stored in UTC, so the instants are compared, not
        # the strings.
        self.assertEqual(parse_datetime(response.data["closed_at"]), ticket.closed_at)
        self.assertEqual(Notification.objects.filter(user=self.farmer,
                                                     category="general").count(), 2)

    def test_a_requester_reopens_only_from_resolved_or_closed(self):
        for name, payload in (("reopen", {"note": "Still not refunded."}), ("reopen", {})):
            response = self.act(self.farmer_client, name, payload)
            self.assertEqual(response.status_code, 400, f"{name}: {response.data}")
        self.assertEqual(self.refresh().status, Ticket.Status.OPEN)

        self.act(self.agent_client, "assign", {"assignee": self.agent.id})
        self.act(self.agent_client, "respond", {"message": "Working on it."})
        self.act(self.agent_client, "resolve", {"resolution": "Refunded."})
        before = Notification.objects.filter(user=self.agent, category="task").count()
        response = self.act(self.farmer_client, "reopen", {"note": "The money never arrived."})
        self.assertEqual(response.status_code, 200, response.data)
        ticket = self.refresh()
        self.assertEqual(ticket.status, Ticket.Status.OPEN)
        self.assertIsNone(ticket.resolved_at)  # so it stops counting as resolved
        self.assertIsNone(ticket.closed_at)
        self.assertEqual(ticket.resolution, "Refunded.")  # kept as what support already tried
        self.assertEqual(ticket.messages.filter(is_internal=False).count(), 2)  # the reply + the note
        self.assertEqual(ticket.messages.filter(body="The money never arrived.").count(), 1)
        # The agent working it is the counterparty of a reopen, and hears about it once.
        self.assertEqual(Notification.objects.filter(user=self.agent, category="task").count(),
                         before + 1)
        self.assertEqual(self.act(self.farmer_client, "reopen",
                                  {"note": "again"}).status_code, 400)

    def test_staff_may_reopen_and_an_outsider_may_not_touch_it(self):
        self.ticket.status = Ticket.Status.CLOSED
        self.ticket.save(update_fields=["status"])
        response = self.act(self.colleague_client, "reopen", {"note": "Re-triaging this."})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.refresh().status, Ticket.Status.OPEN)

        outsider = client_for(make_user("flow_outsider"))
        self.assertEqual(post(outsider, f"{self.url}reopen/", {"note": "mine"}).status_code, 404)
        with self.assertRaises(PermissionDenied):
            services.reopen_ticket(ticket_id=self.ticket.id, actor=make_user("flow_none2"),
                                   note="no")

    def test_waiting_is_the_only_way_into_pending_user(self):
        response = self.act(self.agent_client, "waiting", {"note": "Need the order id."})
        self.assertEqual(response.status_code, 400, response.data)  # open -> pending_user
        self.act(self.agent_client, "respond", {"message": "One detail, please."})
        response = self.act(self.agent_client, "waiting", {"note": "Send the order id."})
        self.assertEqual(response.status_code, 200, response.data)
        ticket = self.refresh()
        self.assertEqual(ticket.status, Ticket.Status.PENDING_USER)
        self.assertEqual(response.data["status_display"], "Waiting on you")
        self.assertEqual(ticket.messages.filter(body="Send the order id.").count(), 1)
        # The requester is told twice: the answer, then the hold that asks for the id.
        self.assertEqual(Notification.objects.filter(user=self.farmer,
                                                     category="task").count(), 2)
        # Held tickets are not held twice: only a reply moves them.
        self.assertEqual(self.act(self.agent_client, "waiting",
                                  {"note": "still waiting"}).status_code, 400)

    def test_a_reply_on_a_resolved_thread_is_refused_until_it_is_reopened(self):
        self.act(self.agent_client, "respond", {"message": "Fixed for you."})
        self.act(self.agent_client, "resolve", {"resolution": "Refunded."})
        response = post(self.farmer_client, f"{self.url}messages/",
                        {"body": "But the invoice is still wrong."})
        self.assertEqual(response.status_code, 400, response.data)
        self.assertIn("reopen", str(response.data["error"]["errors"]).lower())

        self.act(self.farmer_client, "reopen", {"note": "The invoice is still wrong."})
        response = post(self.farmer_client, f"{self.url}messages/",
                        {"body": "See the second line."})
        self.assertEqual(response.status_code, 201, response.data)
        # The queue still owns a resolved thread and may annotate it.
        self.assertEqual(post(self.agent_client, f"{self.url}messages/",
                              {"body": "Noted for the finance desk."}).status_code, 201)

    def test_the_documented_walk_through_the_graph_is_the_only_one(self):
        steps = (
            ("agent", "respond", {"message": "Looking into the payment log."},
             Ticket.Status.IN_PROGRESS),
            ("agent", "waiting", {"note": "Please send the invoice number."},
             Ticket.Status.PENDING_USER),
            ("farmer", "respond", {"message": "It is INV-4471."}, Ticket.Status.IN_PROGRESS),
            ("agent", "resolve", {"resolution": "Refunded in full."}, Ticket.Status.RESOLVED),
            ("agent", "close", {"note": "Duplicate line fixed at source."},
             Ticket.Status.CLOSED),
            ("farmer", "reopen", {"note": "The refund never arrived."}, Ticket.Status.OPEN),
        )
        clients = {"agent": self.agent_client, "farmer": self.farmer_client}
        for who, name, payload, expected in steps:
            response = self.act(clients[who], name, payload)
            self.assertEqual(response.status_code, 200, f"{name}: {response.data}")
            self.assertEqual(self.refresh().status, expected, name)
            if name == "resolve":
                # The resolution text is the staff's own words, kept on the row.
                self.assertEqual(self.ticket.resolution, payload["resolution"])

        # Back at `open`, only `in_progress` is reachable.
        for name, payload in (("resolve", {"resolution": "x"}), ("close", {"note": "x"}),
                              ("waiting", {"note": "x"}), ("reopen", {"note": "x"})):
            response = self.act(self.admin_client, name, payload)
            self.assertEqual(response.status_code, 400, f"{name}: {response.data}")
            self.assertIn("Cannot move this ticket", str(response.data["error"]["errors"]))

    def test_transitions_are_the_declared_graph_and_nothing_else(self):
        self.assertEqual(services.TRANSITIONS[Ticket.Status.OPEN],
                         {Ticket.Status.IN_PROGRESS})
        self.assertEqual(services.TRANSITIONS[Ticket.Status.IN_PROGRESS],
                         {Ticket.Status.PENDING_USER, Ticket.Status.RESOLVED})
        self.assertEqual(services.TRANSITIONS[Ticket.Status.PENDING_USER],
                         {Ticket.Status.IN_PROGRESS})
        self.assertEqual(services.TRANSITIONS[Ticket.Status.RESOLVED],
                         {Ticket.Status.CLOSED, Ticket.Status.OPEN})
        self.assertEqual(services.TRANSITIONS[Ticket.Status.CLOSED], {Ticket.Status.OPEN})
        self.assertEqual(services.OPEN_STATUSES,
                         [Ticket.Status.OPEN, Ticket.Status.IN_PROGRESS,
                          Ticket.Status.PENDING_USER])

    def test_moving_a_missing_ticket_is_a_clean_validation_error(self):
        for func, extra in ((services.resolve_ticket, {"resolution": "done"}),
                           (services.close_ticket, {"note": "done"}),
                           (services.reopen_ticket, {"note": "done"}),
                           (services.respond, {"body": "a reply"})):
            with self.assertRaises(ValidationError):
                func(ticket_id=self.ticket.id + 9_000, actor=self.agent, **extra)

    def test_is_staff_actor_reads_approved_grants(self):
        self.assertFalse(services.is_staff_actor(self.farmer))
        self.assertTrue(services.is_staff_actor(self.agent))
        self.assertTrue(services.is_staff_actor(self.admin))
        self.assertFalse(services.is_staff_actor(make_user("flow_anon_farmer")))

    def test_a_real_jwt_session_reaches_the_same_endpoints(self):
        client = auth_client(self.agent)
        rows = client.get(TICKETS).data
        self.assertEqual(rows["count"], 1)
        self.assertEqual(rows["results"][0]["code"], self.ticket.code)
        self.assertTrue(rows["results"][0]["can_moderate"])
        response = client.post(f"{self.url}respond/", {"message": "Answering by JWT."},
                               format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["assignee"], None)


class TicketModelTests(TestCase):
    def test_properties_report_the_thread_honestly(self):
        farmer = make_user("model_farmer")
        agent = make_user("model_agent")
        grant_role(agent, Role.SUPPORT)
        ticket = make_aged_ticket(farmer, timedelta(hours=5))
        self.assertFalse(ticket.is_resolved_or_closed)
        self.assertIsNone(ticket.resolution_hours)
        self.assertEqual(ticket.last_activity_at, max(ticket.created_at, ticket.updated_at))

        message = make_message(ticket, farmer, body="Hello there")
        self.assertEqual(ticket.last_activity_at, message.created_at)

        ticket.resolved_at = timezone.now()
        self.assertAlmostEqual(ticket.resolution_hours, Decimal("5.00"), places=1)
        for status in (Ticket.Status.RESOLVED, Ticket.Status.CLOSED):
            ticket.status = status
            self.assertTrue(ticket.is_resolved_or_closed)
        for status in (Ticket.Status.OPEN, Ticket.Status.IN_PROGRESS,
                       Ticket.Status.PENDING_USER):
            ticket.status = status
            self.assertFalse(ticket.is_resolved_or_closed)

    def test_codes_unique_and_the_related_names_hold(self):
        farmer = make_user("model_farmer2")
        helper = make_user("model_helper")
        codes = {make_ticket(farmer).code for _ in range(5)}
        self.assertEqual(len(codes), 5)
        self.assertEqual(Ticket.objects.filter(requester=farmer).count(), 5)
        ticket = Ticket.objects.filter(requester=farmer).first()
        self.assertEqual(str(ticket), f"{ticket.code} - {ticket.title}")
        make_message(ticket, helper, body="A word")
        self.assertEqual(helper.ticket_messages.count(), 1)
        self.assertIn("message by model_helper", str(helper.ticket_messages.first()))

    def test_an_unassigned_ticket_keeps_the_assignee_related_name_empty(self):
        farmer = make_user("model_farmer3")
        agent = make_user("model_agent3")
        grant_role(agent, Role.SUPPORT)
        self.assertEqual(agent.assigned_tickets.count(), 0)
        services.assign_ticket(ticket_id=make_ticket(farmer).id, actor=agent,
                               assignee_id=agent.id)
        self.assertEqual(agent.assigned_tickets.count(), 1)


class SupportDashboardTests(TestCase):
    def setUp(self):
        cache.clear()
        self.agent = make_user("dash_agent")
        self.colleague = make_user("dash_colleague")
        self.farmer = make_user("dash_farmer")
        self.admin = make_user("dash_admin", is_staff=True)
        for staff in (self.agent, self.colleague):
            grant_role(staff, Role.SUPPORT)
        self.agent_client = client_for(self.agent)

    def test_metric_keys_are_exactly_the_contract_and_an_empty_queue_is_honest_zeros(self):
        payload = build(self.agent, timezone.localdate())
        self.assertEqual([item["key"] for item in payload["metrics"]], METRIC_KEYS)
        metrics = metrics_of(payload)
        for key in METRIC_KEYS:
            self.assertEqual(metrics[key]["value"], 0, key)
        self.assertEqual(metrics["avg_resolution_hours"]["value"], 0.0)
        self.assertIn("no resolved tickets", metrics["avg_resolution_hours"]["hint"])
        self.assertEqual(payload["focus"]["tickets"], [])
        self.assertTrue(payload["focus"]["title"])
        for item in payload["metrics"]:
            self.assertEqual(set(item), {"key", "label", "value", "hint"})

    def test_an_agent_counts_their_own_queue_not_the_whole_platform(self):
        make_ticket(self.farmer, assignee=self.agent, status=Ticket.Status.IN_PROGRESS)
        make_ticket(self.farmer)  # unclaimed - still part of the agent's queue
        make_ticket(self.farmer, assignee=self.colleague, status=Ticket.Status.IN_PROGRESS)
        make_ticket(self.farmer, assignee=self.colleague, status=Ticket.Status.RESOLVED,
                    resolved_at=timezone.now())

        metrics = metrics_of(build(self.agent, timezone.localdate()))
        self.assertEqual(metrics["in_progress_tickets"]["value"], 1)
        self.assertEqual(metrics["open_tickets"]["value"], 1)
        self.assertEqual(metrics["unassigned_tickets"]["value"], 1)
        self.assertEqual(metrics["resolved_tickets"]["value"], 0)

        metrics = metrics_of(build(self.admin, timezone.localdate()))
        self.assertEqual(metrics["in_progress_tickets"]["value"], 2)
        self.assertEqual(metrics["resolved_tickets"]["value"], 1)
        self.assertEqual(metrics["unassigned_tickets"]["value"], 1)

    def test_avg_resolution_hours_is_a_real_mean_over_resolved_rows(self):
        for assignee, hours in ((self.agent, 2), (self.agent, 4), (self.colleague, 30)):
            ticket = make_aged_ticket(self.farmer, timedelta(hours=hours), assignee=assignee,
                                      status=Ticket.Status.RESOLVED)
            ticket.resolved_at = ticket.created_at + timedelta(hours=hours)
            ticket.save(update_fields=["resolved_at"])

        metrics = metrics_of(build(self.agent, timezone.localdate()))
        self.assertEqual(metrics["resolved_tickets"]["value"], 2)
        self.assertAlmostEqual(metrics["avg_resolution_hours"]["value"], 3.0, places=1)
        self.assertIn("mean over 2 resolved tickets", metrics["avg_resolution_hours"]["hint"])

        metrics = metrics_of(build(self.admin, timezone.localdate()))
        self.assertAlmostEqual(metrics["avg_resolution_hours"]["value"], 12.0, places=1)
        self.assertIn("mean over 3 resolved tickets", metrics["avg_resolution_hours"]["hint"])

        # A resolved row with no stamp is counted as resolved but never averaged.
        make_ticket(self.farmer, status=Ticket.Status.RESOLVED, assignee=self.agent)
        metrics = metrics_of(build(self.agent, timezone.localdate()))
        self.assertEqual(metrics["resolved_tickets"]["value"], 3)
        self.assertAlmostEqual(metrics["avg_resolution_hours"]["value"], 3.0, places=1)
        self.assertIn("mean over 2 resolved tickets", metrics["avg_resolution_hours"]["hint"])

    def test_a_reopened_ticket_stops_counting_towards_the_average(self):
        ticket = make_aged_ticket(self.farmer, timedelta(hours=6), assignee=self.agent,
                                  status=Ticket.Status.IN_PROGRESS)
        services.resolve_ticket(ticket_id=ticket.id, actor=self.agent, resolution="Refunded.")
        self.assertEqual(metrics_of(build(self.agent, timezone.localdate()))
                         ["resolved_tickets"]["value"], 1)
        services.reopen_ticket(ticket_id=ticket.id, actor=self.farmer, note="Not credited.")
        metrics = metrics_of(build(self.agent, timezone.localdate()))
        self.assertEqual(metrics["resolved_tickets"]["value"], 0)
        self.assertEqual(metrics["avg_resolution_hours"]["value"], 0.0)
        self.assertEqual(metrics["open_tickets"]["value"], 1)

    def test_message_and_internal_note_counts_are_this_queue_and_this_day(self):
        ticket = make_ticket(self.farmer, assignee=self.agent)
        make_message(ticket, self.agent, body="Answering the farmer today.")
        make_message(ticket, self.agent, body="Internal only.", is_internal=True)
        metrics = metrics_of(build(self.agent, timezone.localdate()))
        self.assertEqual(metrics["messages_today"]["value"], 2)
        self.assertEqual(metrics["internal_notes"]["value"], 1)

        older = make_message(ticket, self.farmer, body="Asked two days back")
        older.created_at = timezone.localtime() - timedelta(days=2)
        older.save(update_fields=["created_at"])
        metrics = metrics_of(build(self.agent, timezone.localdate()))
        self.assertEqual(metrics["messages_today"]["value"], 2)
        self.assertEqual(metrics["internal_notes"]["value"], 1)
        # A colleague's queue does not include this ticket at all.
        metrics = metrics_of(build(self.colleague, timezone.localdate()))
        self.assertEqual(metrics["messages_today"]["value"], 0)

    def test_urgent_and_pending_counts_ignore_finished_tickets(self):
        make_ticket(self.farmer, priority=Ticket.Priority.URGENT)
        make_ticket(self.farmer, priority=Ticket.Priority.URGENT,
                    status=Ticket.Status.IN_PROGRESS, assignee=self.agent)
        make_ticket(self.farmer, priority=Ticket.Priority.URGENT,
                    status=Ticket.Status.CLOSED, assignee=self.agent)
        make_ticket(self.farmer, status=Ticket.Status.PENDING_USER, assignee=self.agent)
        metrics = metrics_of(build(self.agent, timezone.localdate()))
        self.assertEqual(metrics["urgent_tickets"]["value"], 2)
        self.assertEqual(metrics["pending_user_tickets"]["value"], 1)
        self.assertEqual(metrics["open_tickets"]["value"], 1)

    def test_focus_lists_the_five_most_urgent_live_tickets_of_this_queue(self):
        for offset in range(4):
            make_ticket(self.farmer, title=f"Low {offset}", priority=Ticket.Priority.LOW)
        make_ticket(self.farmer, title="Harvest lost", priority=Ticket.Priority.URGENT)
        make_ticket(self.farmer, title="Cold chain broken", priority=Ticket.Priority.HIGH,
                    status=Ticket.Status.IN_PROGRESS, assignee=self.agent)
        make_ticket(self.farmer, title="Already resolved", priority=Ticket.Priority.URGENT,
                    status=Ticket.Status.RESOLVED, assignee=self.agent)
        make_ticket(self.farmer, title="Somebody else is on it", priority=Ticket.Priority.URGENT,
                    status=Ticket.Status.IN_PROGRESS, assignee=self.colleague)

        focus = build(self.agent, timezone.localdate())["focus"]["tickets"]
        self.assertEqual(len(focus), 5)
        self.assertEqual([row["title"] for row in focus][:2],
                         ["Harvest lost", "Cold chain broken"])
        titles = [row["title"] for row in focus]
        self.assertNotIn("Already resolved", titles)
        self.assertNotIn("Somebody else is on it", titles)

        row = focus[0]
        self.assertEqual(set(row), {"id", "code", "title", "status", "status_display",
                                   "priority", "priority_display", "category", "requester",
                                   "assignee", "created_at", "waiting_hours", "label",
                                   "hint", "to"})
        self.assertEqual(row["to"], "/support/tickets")
        self.assertTrue(row["label"].startswith(row["code"]))
        self.assertIn("Urgent", row["hint"])
        self.assertIn("still unassigned", row["hint"])
        self.assertNotIn("unassigned", focus[1]["hint"])  # the assigned one reads differently
        self.assertGreaterEqual(row["waiting_hours"], 0)
        self.assertIsInstance(row["id"], int)

    def test_the_dashboard_endpoint_returns_the_support_payload(self):
        make_ticket(self.farmer)
        response = self.agent_client.get(DASHBOARD, {"role": "support"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["role"], "support")
        self.assertEqual(response.data["role_label"], "Support Staff")
        self.assertEqual(response.data["source"], "this installation's SQLite database")
        self.assertEqual([item["key"] for item in response.data["metrics"]], METRIC_KEYS)
        self.assertEqual(metrics_of(response.data)["unassigned_tickets"]["value"], 1)
        self.assertEqual(response.data["focus"]["tickets"][0]["requester"], "dash_farmer")

        refused = client_for(self.farmer).get(DASHBOARD, {"role": "support"})
        self.assertEqual(refused.status_code, 403, refused.data)
        self.assertIn("support", refused.data["error"]["message"])

    def test_builder_is_registered_for_the_support_workspace(self):
        from dashboards.registry import BUILDERS

        self.assertIs(BUILDERS.get(Role.SUPPORT), build)
