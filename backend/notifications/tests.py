from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from notifications.models import Notification
from notifications.services import notify


class NotificationApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    # ---- auth ----
    def test_unauthenticated_list_is_401(self):
        anon = APIClient()
        res = anon.get("/api/v1/notifications/")
        self.assertEqual(res.status_code, 401)

    def test_list_is_paginated_and_scoped_to_owner(self):
        Notification.objects.create(user=self.user, title="mine", category="task")
        Notification.objects.create(user=self.other, title="theirs", category="task")
        res = self.client.get("/api/v1/notifications/")
        self.assertEqual(res.status_code, 200)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, res.data)
        titles = [n["title"] for n in res.data["results"]]
        self.assertEqual(titles, ["mine"])

    # ---- serializer shape ----
    def test_serializer_fields(self):
        n = Notification.objects.create(
            user=self.user, title="T", message="M", category="order", link="/orders/1"
        )
        res = self.client.get(f"/api/v1/notifications/{n.id}/")
        self.assertEqual(res.status_code, 200)
        for f in ("id", "title", "message", "category", "category_display",
                  "is_read", "link", "created_at"):
            self.assertIn(f, res.data)
        self.assertEqual(res.data["category"], "order")
        self.assertEqual(res.data["category_display"], "Order")
        self.assertEqual(res.data["link"], "/orders/1")

    # ---- isolation ----
    def test_other_users_notification_not_listable(self):
        foreign = Notification.objects.create(user=self.other, title="hidden")
        res = self.client.get("/api/v1/notifications/")
        self.assertNotIn(foreign.id, [n["id"] for n in res.data["results"]])

    def test_other_users_notification_not_actionable(self):
        foreign = Notification.objects.create(user=self.other, title="hidden")
        res = self.client.post(f"/api/v1/notifications/{foreign.id}/read/")
        self.assertEqual(res.status_code, 404)
        foreign.refresh_from_db()
        self.assertFalse(foreign.is_read)

    def test_delete_other_users_notification_is_404(self):
        foreign = Notification.objects.create(user=self.other, title="hidden")
        res = self.client.delete(f"/api/v1/notifications/{foreign.id}/")
        self.assertEqual(res.status_code, 404)
        self.assertTrue(Notification.objects.filter(id=foreign.id).exists())

    # ---- read/unread toggle ----
    def test_toggle_read_then_unread(self):
        n = Notification.objects.create(user=self.user, title="t", is_read=False)
        res = self.client.post(f"/api/v1/notifications/{n.id}/read/")
        self.assertEqual(res.status_code, 200)
        n.refresh_from_db()
        self.assertTrue(n.is_read)
        self.assertIsNotNone(n.read_at)

        res = self.client.post(f"/api/v1/notifications/{n.id}/unread/")
        self.assertEqual(res.status_code, 200)
        n.refresh_from_db()
        self.assertFalse(n.is_read)
        self.assertIsNone(n.read_at)

    # ---- mark all read ----
    def test_mark_all_read_scoped_to_user(self):
        Notification.objects.create(user=self.user, title="a", is_read=False)
        Notification.objects.create(user=self.user, title="b", is_read=False)
        other_unread = Notification.objects.create(user=self.other, title="c", is_read=False)
        res = self.client.post("/api/v1/notifications/mark-all-read/")
        self.assertEqual(res.status_code, 200)
        self.assertFalse(Notification.objects.filter(user=self.user, is_read=False).exists())
        other_unread.refresh_from_db()
        self.assertFalse(other_unread.is_read)

    # ---- clear read ----
    def test_clear_read_only_deletes_read(self):
        keep = Notification.objects.create(user=self.user, title="unread", is_read=False)
        Notification.objects.create(user=self.user, title="read", is_read=True)
        other_read = Notification.objects.create(user=self.other, title="other read", is_read=True)
        res = self.client.post("/api/v1/notifications/clear-read/")
        self.assertEqual(res.status_code, 200)
        remaining = set(Notification.objects.filter(user=self.user).values_list("id", flat=True))
        self.assertEqual(remaining, {keep.id})
        self.assertTrue(Notification.objects.filter(id=other_read.id).exists())

    # ---- unread count ----
    def test_unread_count_math(self):
        Notification.objects.create(user=self.user, title="u1", is_read=False)
        Notification.objects.create(user=self.user, title="u2", is_read=False)
        Notification.objects.create(user=self.user, title="r1", is_read=True)
        Notification.objects.create(user=self.other, title="o1", is_read=False)
        res = self.client.get("/api/v1/notifications/unread-count/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 2)

    # ---- category filter ----
    def test_category_filter(self):
        Notification.objects.create(user=self.user, title="task one", category="task")
        Notification.objects.create(user=self.user, title="order one", category="order")
        res = self.client.get("/api/v1/notifications/?category=task")
        self.assertEqual(res.status_code, 200)
        titles = [n["title"] for n in res.data["results"]]
        self.assertEqual(titles, ["task one"])

    def test_unread_only_filter(self):
        Notification.objects.create(user=self.user, title="u", is_read=False)
        Notification.objects.create(user=self.user, title="r", is_read=True)
        res = self.client.get("/api/v1/notifications/?unread_only=true")
        titles = [n["title"] for n in res.data["results"]]
        self.assertEqual(titles, ["u"])

    # ---- delete own ----
    def test_delete_own_notification(self):
        n = Notification.objects.create(user=self.user, title="bye")
        res = self.client.delete(f"/api/v1/notifications/{n.id}/")
        self.assertEqual(res.status_code, 204)
        self.assertFalse(Notification.objects.filter(id=n.id).exists())


class NotifyServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("gopal", "g@example.com", "StrongPass!234")

    def test_notify_creates_row(self):
        n = notify(self.user, "Order placed", "Your order is confirmed", category="order", link="/o/1")
        self.assertIsNotNone(n)
        self.assertEqual(Notification.objects.filter(user=self.user, category="order").count(), 1)
        self.assertEqual(n.title, "Order placed")
        self.assertFalse(n.is_read)
        self.assertEqual(n.link, "/o/1")

    def test_notify_truncates_long_title(self):
        n = notify(self.user, "x" * 300, "body")
        self.assertEqual(len(n.title), 200)

    def test_notify_survives_none_user(self):
        result = notify(None, "title", "message")
        self.assertIsNone(result)
        self.assertEqual(Notification.objects.count(), 0)

    def test_notify_defaults_are_safe(self):
        n = notify(self.user, "Just a title")
        self.assertIsNotNone(n)
        self.assertEqual(n.category, "general")
        self.assertEqual(n.message, "")
        self.assertEqual(n.link, "")
        self.assertFalse(n.is_read)
