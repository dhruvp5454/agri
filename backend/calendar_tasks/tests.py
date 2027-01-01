from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from calendar_tasks.models import FarmTask
from farms.models import Farm
from notifications.models import Notification


class FarmTaskApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.farm = Farm.objects.create(owner=self.user, name="Field A", location="Anand",
                                        area=Decimal("2.0"))
        self.today = timezone.localdate()
        self.payload = {
            "title": "Spray for pink bollworm", "farm": self.farm.id,
            "task_type": "pest_monitoring", "due_date": self.today.isoformat(),
            "priority": "high",
        }

    def test_unauthenticated_is_401(self):
        anon = APIClient()
        self.assertEqual(anon.get("/api/v1/tasks/").status_code, 401)
        self.assertEqual(anon.get("/api/v1/tasks/dashboard/").status_code, 401)

    def test_create_and_persist(self):
        res = self.client.post("/api/v1/tasks/", self.payload, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        fetched = self.client.get(f"/api/v1/tasks/{res.data['id']}/")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.data["title"], self.payload["title"])
        self.assertEqual(fetched.data["status"], "pending")

    def test_title_and_due_date_required(self):
        res = self.client.post("/api/v1/tasks/", {k: v for k, v in self.payload.items()
                                                  if k != "due_date"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("due_date", res.data["error"]["errors"])
        res = self.client.post("/api/v1/tasks/", {**self.payload, "title": "   "}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("title", res.data["error"]["errors"])

    def test_pagination_shape(self):
        self.client.post("/api/v1/tasks/", self.payload, format="json")
        res = self.client.get("/api/v1/tasks/")
        self.assertEqual(res.status_code, 200)
        for key in ("count", "next", "previous", "results"):
            self.assertIn(key, res.data)
        self.assertEqual(res.data["count"], 1)

    def test_complete_action_persists_and_notifies(self):
        res = self.client.post("/api/v1/tasks/", self.payload, format="json")
        task_id = res.data["id"]
        res = self.client.post(f"/api/v1/tasks/{task_id}/complete/", {}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], "completed")
        task = FarmTask.objects.get(pk=task_id)
        self.assertIsNotNone(task.completed_at)
        self.assertFalse(task.is_overdue)
        self.assertTrue(Notification.objects.filter(user=self.user, title="Task completed").exists())

    def test_overdue_and_upcoming_filters(self):
        FarmTask.objects.create(farmer=self.user, title="Late weeding",
                                due_date=self.today - timedelta(days=3), task_type="other")
        FarmTask.objects.create(farmer=self.user, title="Buy seeds",
                                due_date=self.today + timedelta(days=5), task_type="sowing")
        FarmTask.objects.create(farmer=self.user, title="Done thing",
                                due_date=self.today - timedelta(days=10),
                                status=FarmTask.Status.COMPLETED,
                                completed_at=timezone.now())
        overdue = self.client.get("/api/v1/tasks/?status=overdue")
        self.assertEqual([t["title"] for t in overdue.data["results"]], ["Late weeding"])
        self.assertTrue(overdue.data["results"][0]["is_overdue"])
        upcoming = self.client.get("/api/v1/tasks/?status=upcoming")
        self.assertEqual([t["title"] for t in upcoming.data["results"]], ["Buy seeds"])
        completed = self.client.get("/api/v1/tasks/?status=completed")
        self.assertEqual(completed.data["count"], 1)

    def test_search_and_farm_and_priority_filters(self):
        FarmTask.objects.create(farmer=self.user, title="Irrigate north plot",
                                farm=self.farm, due_date=self.today, task_type="irrigation",
                                priority="low")
        FarmTask.objects.create(farmer=self.user, title="Harvest wheat",
                                due_date=self.today, task_type="harvesting", priority="high")
        res = self.client.get("/api/v1/tasks/?search=irrigate")
        self.assertEqual(res.data["count"], 1)
        res = self.client.get(f"/api/v1/tasks/?farm={self.farm.id}")
        self.assertEqual(res.data["count"], 1)
        res = self.client.get("/api/v1/tasks/?priority=high")
        self.assertEqual(res.data["count"], 1)
        res = self.client.get("/api/v1/tasks/?task_type=harvesting")
        self.assertEqual(res.data["count"], 1)

    def test_ownership_isolation(self):
        task = FarmTask.objects.create(farmer=self.other, title="Sita's task",
                                       due_date=self.today)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{task.id}/").status_code, 404)
        self.assertEqual(self.client.post(f"/api/v1/tasks/{task.id}/complete/",
                                          {}, format="json").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/tasks/").data["count"], 0)

    def test_farm_must_belong_to_farmer(self):
        foreign_farm = Farm.objects.create(owner=self.other, name="Sita field",
                                           location="X", area=Decimal("1"))
        res = self.client.post("/api/v1/tasks/", {**self.payload, "farm": foreign_farm.id},
                               format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("farm", res.data["error"]["errors"])

    def test_dashboard_counts_and_lists(self):
        FarmTask.objects.create(farmer=self.user, title="Overdue one",
                                 due_date=self.today - timedelta(days=2))
        FarmTask.objects.create(farmer=self.user, title="Due today", due_date=self.today)
        FarmTask.objects.create(farmer=self.user, title="Next week-ish",
                                 due_date=self.today + timedelta(days=4))
        FarmTask.objects.create(farmer=self.user, title="Far future",
                                 due_date=self.today + timedelta(days=30))
        done = FarmTask.objects.create(farmer=self.user, title="Finished this week",
                                       due_date=self.today,
                                       status=FarmTask.Status.COMPLETED,
                                       completed_at=timezone.now())
        res = self.client.get("/api/v1/tasks/dashboard/")
        self.assertEqual(res.status_code, 200, res.data)
        upcoming_titles = [t["title"] for t in res.data["upcoming"]]
        self.assertEqual(upcoming_titles, ["Due today", "Next week-ish"])  # next 7 days, asc
        self.assertEqual([t["title"] for t in res.data["overdue"]], ["Overdue one"])
        self.assertEqual(res.data["due_today_count"], 1)
        self.assertEqual([t["title"] for t in res.data["completed_this_week"]],
                         ["Finished this week"])
        self.assertEqual(res.data["completed_this_week"][0]["id"], done.id)

    def test_patch_status_completed_sets_completed_at(self):
        res = self.client.post("/api/v1/tasks/", self.payload, format="json")
        res = self.client.patch(f"/api/v1/tasks/{res.data['id']}/",
                                {"status": "completed"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIsNotNone(res.data["completed_at"])

    def test_ordering_by_due_date_ascending(self):
        FarmTask.objects.create(farmer=self.user, title="Later", due_date=self.today + timedelta(days=9))
        FarmTask.objects.create(farmer=self.user, title="Sooner", due_date=self.today + timedelta(days=1))
        res = self.client.get("/api/v1/tasks/")
        self.assertEqual([t["title"] for t in res.data["results"]], ["Sooner", "Later"])
