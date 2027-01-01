"""Offline sync tests.

Three things every group here really guards:

* **idempotency** - a resend of the same `client_batch_id` returns the batch that already
  exists instead of double-applying, and a `client_mutation_id` is unique per user so a
  queued item can only ever be applied once;
* **derived truth** - batch status, the applied/failed counts and the summary are computed
  from the results actually recorded, never asserted from the wire; and
* **ownership without leaking** - another farmer's batch, mutation or row is a 404 (never a
  403 that confirms it exists), the change feed reads only this user's rows through
  `updated_at`, caps at 200, and never echoes a stored `payload`.
"""
from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from calendar_tasks.models import FarmTask
from crops.models import Crop
from farm_finance.models import Transaction
from farms.models import Farm
from notifications.models import Notification
from offline import services
from offline.models import SyncBatch, SyncMutation
from offline.serializers import SyncMutationSerializer
from core.factories import make_user

BATCHES = "/api/v1/offline/batches/"
PENDING = "/api/v1/offline/pending/"
CHANGES = "/api/v1/offline/changes/"
SUMMARY = "/api/v1/offline/summary/"


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def mutation(client_mutation_id, *, resource="tasks", method="POST", path="/api/v1/tasks/",
             payload=None):
    return {"client_mutation_id": client_mutation_id, "resource": resource, "method": method,
            "path": path, "payload": payload if payload is not None else {"title": "x"}}


def register(client, client_batch_id, mutations=None, device_label="phone"):
    return client.post(BATCHES, {
        "client_batch_id": client_batch_id, "device_label": device_label,
        "mutations": mutations if mutations is not None else [mutation("m1")],
    }, format="json")


def result(client, batch_id, mid, status=201, ref="", error=""):
    return client.post(f"{BATCHES}{batch_id}/mutations/{mid}/result/",
                       {"result_status": status, "result_ref": ref, "error": error},
                       format="json")


# ============================================================ model behaviour


class ModelTests(TestCase):
    def setUp(self):
        self.user = make_user("ledger_owner")

    def test_batch_defaults_to_registered(self):
        batch = SyncBatch.objects.create(user=self.user, client_batch_id="b1")
        self.assertEqual(batch.status, SyncBatch.Status.REGISTERED)
        self.assertEqual(batch.mutation_count, 0)
        self.assertIsNone(batch.completed_at)

    def test_batch_str_uses_device_label(self):
        batch = SyncBatch.objects.create(user=self.user, client_batch_id="b1",
                                         device_label="Nokia 105")
        self.assertIn("Nokia 105", str(batch))

    def test_mutation_applied_failed_resolved_flags(self):
        batch = SyncBatch.objects.create(user=self.user, client_batch_id="b1")
        pending = SyncMutation.objects.create(user=self.user, batch=batch,
                                              client_mutation_id="p", method="POST", path="/x")
        applied = SyncMutation.objects.create(user=self.user, batch=batch,
                                              client_mutation_id="a", method="POST", path="/x",
                                              result_status=200)
        created = SyncMutation.objects.create(user=self.user, batch=batch,
                                              client_mutation_id="c", method="POST", path="/x",
                                              result_status=201)
        failed = SyncMutation.objects.create(user=self.user, batch=batch,
                                             client_mutation_id="f", method="DELETE", path="/x",
                                             result_status=404)
        server_error = SyncMutation.objects.create(user=self.user, batch=batch,
                                                   client_mutation_id="s", method="POST",
                                                   path="/x", result_status=500)
        self.assertFalse(pending.is_applied)
        self.assertFalse(pending.is_resolved)
        self.assertTrue(applied.is_applied)
        self.assertTrue(created.is_applied)
        self.assertTrue(failed.is_failed)
        self.assertTrue(server_error.is_failed)

    def test_mutation_str_shows_state(self):
        batch = SyncBatch.objects.create(user=self.user, client_batch_id="b1")
        m = SyncMutation.objects.create(user=self.user, batch=batch, client_mutation_id="m",
                                        method="POST", path="/api/v1/tasks/")
        self.assertIn("pending", str(m))
        m.result_status = 201
        self.assertIn("201", str(m))

    def test_client_batch_id_unique_per_user(self):
        SyncBatch.objects.create(user=self.user, client_batch_id="dup")
        from django.db.utils import IntegrityError
        with self.assertRaises(IntegrityError):
            SyncBatch.objects.create(user=self.user, client_batch_id="dup")

    def test_client_batch_id_can_repeat_for_a_different_user(self):
        SyncBatch.objects.create(user=self.user, client_batch_id="shared")
        other = make_user("ledger_other")
        SyncBatch.objects.create(user=other, client_batch_id="shared")
        self.assertEqual(SyncBatch.objects.filter(client_batch_id="shared").count(), 2)

    def test_client_mutation_id_unique_per_user(self):
        batch = SyncBatch.objects.create(user=self.user, client_batch_id="b1")
        SyncMutation.objects.create(user=self.user, batch=batch, client_mutation_id="m",
                                    method="POST", path="/x")
        from django.db.utils import IntegrityError
        with self.assertRaises(IntegrityError):
            SyncMutation.objects.create(user=self.user, batch=batch, client_mutation_id="m",
                                        method="POST", path="/x")


# ============================================================ register_batch


class RegisterBatchServiceTests(TestCase):
    def setUp(self):
        self.user = make_user("reg_user")

    def test_registers_batch_and_reports_all_pending(self):
        batch, applied, pending = services.register_batch(
            user=self.user, client_batch_id="b1",
            mutations=[mutation("m1"), mutation("m2", resource="crops")])
        self.assertEqual(batch.status, SyncBatch.Status.REGISTERED)
        self.assertEqual(applied, [])
        self.assertEqual(set(pending), {"m1", "m2"})
        self.assertEqual(batch.mutation_count, 2)

    def test_empty_batch_stays_completed_with_nothing_owed(self):
        batch, applied, pending = services.register_batch(user=self.user, client_batch_id="b1",
                                                           mutations=[])
        self.assertEqual(pending, [])
        self.assertEqual(batch.mutation_count, 0)
        # zero mutations resolve trivially "complete" but nothing has been applied
        self.assertEqual(batch.applied_count, 0)

    def test_is_idempotent_returns_existing_batch(self):
        first, _, _ = services.register_batch(user=self.user, client_batch_id="b1",
                                              mutations=[mutation("m1")])
        second, applied, pending = services.register_batch(
            user=self.user, client_batch_id="b1", mutations=[mutation("m1"), mutation("m2")])
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(SyncBatch.objects.count(), 1)
        # re-registration never added m2 - the batch keeps the mutations first recorded
        self.assertEqual(second.mutation_count, 1)

    def test_idempotent_returns_recorded_outcomes(self):
        batch, _, _ = services.register_batch(user=self.user, client_batch_id="b1",
                                              mutations=[mutation("m1"), mutation("m2")])
        services.record_result(user=self.user, batch_id=batch.pk, client_mutation_id="m1",
                               result_status=200)
        _, applied, pending = services.register_batch(user=self.user, client_batch_id="b1",
                                                      mutations=[])
        self.assertEqual(applied, ["m1"])
        self.assertEqual(pending, ["m2"])

    def test_duplicate_mutation_id_in_same_batch_is_deduped(self):
        batch, _, pending = services.register_batch(
            user=self.user, client_batch_id="b1", mutations=[mutation("m1"), mutation("m1")])
        self.assertEqual(batch.mutation_count, 1)
        self.assertEqual(pending, ["m1"])

    def test_mutation_id_reused_on_a_new_batch_is_skipped(self):
        services.register_batch(user=self.user, client_batch_id="b1", mutations=[mutation("m1")])
        second, _, pending = services.register_batch(
            user=self.user, client_batch_id="b2", mutations=[mutation("m1"), mutation("m9")])
        self.assertEqual(second.mutation_count, 1)
        self.assertEqual(pending, ["m9"])
        self.assertEqual(SyncMutation.objects.filter(client_mutation_id="m1").count(), 1)

    def test_missing_client_batch_id_is_rejected(self):
        with self.assertRaises(ValidationError):
            services.register_batch(user=self.user, client_batch_id="   ", mutations=[])

    def test_bad_method_rejected_before_storing(self):
        with self.assertRaises(ValidationError):
            services.register_batch(user=self.user, client_batch_id="b1",
                                    mutations=[mutation("m1", method="GET")])

    def test_non_dict_payload_stored_as_empty(self):
        services.register_batch(user=self.user, client_batch_id="b1",
                                mutations=[mutation("m1", payload=["not", "a", "dict"])])
        m = SyncMutation.objects.get(client_mutation_id="m1")
        self.assertEqual(m.payload, {})

    def test_mutation_without_id_is_skipped(self):
        batch, _, pending = services.register_batch(
            user=self.user, client_batch_id="b1",
            mutations=[{"method": "POST", "path": "/x"}, mutation("m2")])
        self.assertEqual(batch.mutation_count, 1)
        self.assertEqual(pending, ["m2"])

    def test_device_label_is_trimmed_and_capped(self):
        batch, _, _ = services.register_batch(user=self.user, client_batch_id="b1",
                                              device_label="   " + "x" * 200, mutations=[])
        self.assertEqual(len(batch.device_label), 120)


# ============================================================ record_result


class RecordResultTests(TestCase):
    def setUp(self):
        self.user = make_user("rr_user")
        self.batch, _, _ = services.register_batch(
            user=self.user, client_batch_id="b1",
            mutations=[mutation("m1"), mutation("m2")])

    def test_first_success_moves_to_partial(self):
        m = services.record_result(user=self.user, batch_id=self.batch.pk,
                                   client_mutation_id="m1", result_status=201)
        self.assertTrue(m.is_applied)
        self.assertIsNotNone(m.applied_at)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.status, SyncBatch.Status.PARTIAL)
        self.assertEqual(self.batch.applied_count, 1)

    def test_all_applied_moves_to_completed(self):
        services.record_result(user=self.user, batch_id=self.batch.pk, client_mutation_id="m1",
                               result_status=200)
        services.record_result(user=self.user, batch_id=self.batch.pk, client_mutation_id="m2",
                               result_status=201)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.status, SyncBatch.Status.COMPLETED)
        self.assertEqual(self.batch.applied_count, 2)

    def test_failure_keeps_partial_and_counts_failed(self):
        services.record_result(user=self.user, batch_id=self.batch.pk, client_mutation_id="m1",
                               result_status=200)
        services.record_result(user=self.user, batch_id=self.batch.pk, client_mutation_id="m2",
                               result_status=422, error="bad")
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.status, SyncBatch.Status.PARTIAL)
        self.assertEqual(self.batch.failed_count, 1)
        m = SyncMutation.objects.get(client_mutation_id="m2")
        self.assertIsNone(m.applied_at)
        self.assertEqual(m.error, "bad")

    def test_records_result_ref(self):
        services.record_result(user=self.user, batch_id=self.batch.pk, client_mutation_id="m1",
                               result_status=201, result_ref="42")
        m = SyncMutation.objects.get(client_mutation_id="m1")
        self.assertEqual(m.result_ref, "42")

    def test_non_numeric_status_rejected(self):
        with self.assertRaises(ValidationError):
            services.record_result(user=self.user, batch_id=self.batch.pk,
                                   client_mutation_id="m1", result_status="oops")

    def test_out_of_range_status_rejected(self):
        with self.assertRaises(ValidationError):
            services.record_result(user=self.user, batch_id=self.batch.pk,
                                   client_mutation_id="m1", result_status=999)

    def test_unknown_batch_raises_lookup_failed(self):
        with self.assertRaises(services.LookupFailed):
            services.record_result(user=self.user, batch_id=99999, client_mutation_id="m1",
                                   result_status=200)

    def test_unknown_mutation_in_own_batch_raises_lookup_failed(self):
        with self.assertRaises(services.LookupFailed):
            services.record_result(user=self.user, batch_id=self.batch.pk,
                                   client_mutation_id="nope", result_status=200)

    def test_cross_user_batch_is_lookup_failed(self):
        other = make_user("rr_other")
        with self.assertRaises(services.LookupFailed):
            services.record_result(user=other, batch_id=self.batch.pk, client_mutation_id="m1",
                                   result_status=200)


# ============================================================ complete_batch


class CompleteBatchTests(TestCase):
    def setUp(self):
        self.user = make_user("cb_user")

    def test_completed_when_all_applied(self):
        batch, _, _ = services.register_batch(user=self.user, client_batch_id="b1",
                                              mutations=[mutation("m1")])
        services.record_result(user=self.user, batch_id=batch.pk, client_mutation_id="m1",
                               result_status=201)
        finished = services.complete_batch(user=self.user, batch_id=batch.pk)
        self.assertEqual(finished.status, SyncBatch.Status.COMPLETED)
        self.assertIsNotNone(finished.completed_at)

    def test_partial_when_one_failed(self):
        batch, _, _ = services.register_batch(
            user=self.user, client_batch_id="b1",
            mutations=[mutation("m1"), mutation("m2")])
        services.record_result(user=self.user, batch_id=batch.pk, client_mutation_id="m1",
                               result_status=200)
        services.record_result(user=self.user, batch_id=batch.pk, client_mutation_id="m2",
                               result_status=404)
        finished = services.complete_batch(user=self.user, batch_id=batch.pk)
        self.assertEqual(finished.status, SyncBatch.Status.PARTIAL)
        self.assertIsNotNone(finished.completed_at)

    def test_nothing_resolved_stays_registered_and_not_notified(self):
        batch, _, _ = services.register_batch(user=self.user, client_batch_id="b1",
                                              mutations=[mutation("m1")])
        finished = services.complete_batch(user=self.user, batch_id=batch.pk)
        self.assertEqual(finished.status, SyncBatch.Status.REGISTERED)
        self.assertIsNone(finished.completed_at)
        self.assertEqual(Notification.objects.count(), 0)

    def test_completion_notifies_owner_once(self):
        batch, _, _ = services.register_batch(user=self.user, client_batch_id="b1",
                                              mutations=[mutation("m1")])
        services.record_result(user=self.user, batch_id=batch.pk, client_mutation_id="m1",
                               result_status=201)
        services.complete_batch(user=self.user, batch_id=batch.pk)
        notice = Notification.objects.get(user=self.user)
        self.assertEqual(notice.category, "system")
        self.assertEqual(notice.link, "/offline")
        # the notification never carries the queued farm note
        self.assertNotIn("title", notice.message)

    def test_complete_unknown_batch_raises(self):
        with self.assertRaises(services.LookupFailed):
            services.complete_batch(user=self.user, batch_id=99999)


# ============================================================ pending list


class PendingServiceTests(TestCase):
    def setUp(self):
        self.user = make_user("pend_user")
        self.batch, _, _ = services.register_batch(
            user=self.user, client_batch_id="b1",
            mutations=[mutation("m1", resource="tasks"), mutation("m2", resource="crops")])

    def test_lists_only_unresolved(self):
        services.record_result(user=self.user, batch_id=self.batch.pk, client_mutation_id="m1",
                               result_status=201)
        rows = list(services.pending_mutations(user=self.user))
        self.assertEqual([m.client_mutation_id for m in rows], ["m2"])

    def test_filters_by_resource(self):
        rows = list(services.pending_mutations(user=self.user, resource="crops"))
        self.assertEqual([m.client_mutation_id for m in rows], ["m2"])

    def test_excludes_other_users(self):
        other = make_user("pend_other")
        services.register_batch(user=other, client_batch_id="o1", mutations=[mutation("o1m")])
        rows = list(services.pending_mutations(user=self.user))
        self.assertTrue(all(m.user_id == self.user.pk for m in rows))
        self.assertEqual(len(rows), 2)


# ============================================================ since parsing


class ParseSinceTests(TestCase):
    def test_parses_full_iso(self):
        dt = services.parse_since("2026-01-02T03:04:05Z")
        self.assertTrue(timezone.is_aware(dt))

    def test_parses_naive_datetime_and_makes_aware(self):
        dt = services.parse_since("2026-01-02T03:04:05")
        self.assertTrue(timezone.is_aware(dt))

    def test_parses_bare_date(self):
        dt = services.parse_since("2026-01-02")
        self.assertTrue(timezone.is_aware(dt))

    def test_rejects_garbage(self):
        for bad in ("yesterday", "01/02/03", "not-a-date", "2026-13-40"):
            with self.assertRaises(ValidationError, msg=bad):
                services.parse_since(bad)

    def test_rejects_empty(self):
        with self.assertRaises(ValidationError):
            services.parse_since("   ")


# ============================================================ change feed


class ChangeFeedTests(TestCase):
    def setUp(self):
        self.user = make_user("feed_user")
        self.other = make_user("feed_other")
        self.since = timezone.now() - timedelta(hours=1)

    def make_task(self, farmer, title):
        return FarmTask.objects.create(farmer=farmer, title=title,
                                       due_date=timezone.localdate())

    def test_includes_own_task_after_edit(self):
        task = self.make_task(self.user, "Spray neem")
        items = services.change_feed(user=self.user, since=self.since)
        hit = [i for i in items if i["resource"] == "tasks" and i["id"] == task.pk]
        self.assertEqual(len(hit), 1)
        self.assertFalse(hit[0]["deleted"])
        self.assertEqual(hit[0]["label"], "Spray neem")

    def test_excludes_other_users_rows(self):
        mine = self.make_task(self.user, "Mine")
        theirs = self.make_task(self.other, "Theirs")
        items = services.change_feed(user=self.user, since=self.since)
        ids = {i["id"] for i in items if i["resource"] == "tasks"}
        self.assertIn(mine.pk, ids)
        self.assertNotIn(theirs.pk, ids)

    def test_farms_and_crops_labels(self):
        farm = Farm.objects.create(owner=self.user, name="Plot 7", location="Nasik",
                                   area=Decimal("2.5"))
        crop = Crop.objects.create(farm=farm, crop_name="Onion", variety="Nasik Red")
        items = services.change_feed(user=self.user, since=self.since, resources=["farms"])
        self.assertIn("Plot 7", [i["label"] for i in items if i["id"] == farm.pk])
        crops = services.change_feed(user=self.user, since=self.since, resources=["crops"])
        self.assertIn("Onion (Nasik Red)", [i["label"] for i in crops if i["id"] == crop.pk])

    def test_crops_only_from_own_farms(self):
        other_farm = Farm.objects.create(owner=self.other, name="Other", location="X",
                                         area=Decimal("1"))
        Crop.objects.create(farm=other_farm, crop_name="Secret")
        items = services.change_feed(user=self.user, since=self.since, resources=["crops"])
        self.assertEqual(items, [])

    def test_finance_label_uses_description(self):
        txn = Transaction.objects.create(farmer=self.user, type="expense", category="seed",
                                         amount=Decimal("150"), date=timezone.localdate(),
                                         description="Bought seed")
        items = services.change_feed(user=self.user, since=self.since, resources=["finance"])
        self.assertEqual([i["label"] for i in items if i["id"] == txn.pk], ["Bought seed"])

    def test_finance_falls_back_to_type_amount(self):
        txn = Transaction.objects.create(farmer=self.user, type="income", category="crop_sale",
                                         amount=Decimal("900"), date=timezone.localdate())
        items = services.change_feed(user=self.user, since=self.since, resources=["finance"])
        label = [i["label"] for i in items if i["id"] == txn.pk][0]
        self.assertIn("Income", label)

    def test_rows_before_since_are_excluded(self):
        task = self.make_task(self.user, "Old")
        # queryset.update() skips the auto_now hook, so the backdated stamp really sticks
        FarmTask.objects.filter(pk=task.pk).update(
            updated_at=timezone.now() - timedelta(days=3))
        items = services.change_feed(user=self.user, since=self.since)
        self.assertNotIn(task.pk, {i["id"] for i in items if i["resource"] == "tasks"})

    def test_caps_at_200(self):
        for i in range(205):
            self.make_task(self.user, f"Task {i}")
        items = services.change_feed(user=self.user, since=self.since, resources=["tasks"])
        self.assertLessEqual(len(items), 200)
        self.assertEqual(len(items), 200)

    def test_detects_deleted_by_comparing_id_sets(self):
        gone = self.make_task(self.user, "Deleted soon")
        gone_id = gone.pk  # Model.delete() clears the instance pk, so capture it first
        known = {"tasks": {gone_id, 4242}}
        gone.delete()
        items = services.change_feed(user=self.user, since=self.since, resources=["tasks"],
                                     known=known)
        deleted = [i for i in items if i["deleted"]]
        ids = {i["id"] for i in deleted}
        self.assertIn(gone_id, ids)    # was known, now gone -> reported deleted
        self.assertIn(4242, ids)       # never existed -> treated as removed
        self.assertTrue(all(i["label"] is None for i in deleted))

    def test_known_existing_id_is_not_reported_deleted(self):
        task = self.make_task(self.user, "Alive")
        items = services.change_feed(user=self.user, since=self.since, resources=["tasks"],
                                     known={"tasks": {task.pk}})
        self.assertFalse(any(i["deleted"] for i in items))

    def test_unknown_resource_token_is_ignored(self):
        self.make_task(self.user, "One")
        items = services.change_feed(user=self.user, since=self.since,
                                     resources=["carrier_pigeon"])
        # no valid token means all resources are used, never a crash
        self.assertTrue(any(i["resource"] == "tasks" for i in items))

    def test_empty_resources_defaults_to_all(self):
        self.make_task(self.user, "One")
        Farm.objects.create(owner=self.user, name="F", location="L", area=Decimal("1"))
        items = services.change_feed(user=self.user, since=self.since, resources=[])
        resources = {i["resource"] for i in items}
        self.assertIn("tasks", resources)
        self.assertIn("farms", resources)

    def test_feed_never_mutates(self):
        self.make_task(self.user, "One")
        before = SyncMutation.objects.count()
        services.change_feed(user=self.user, since=self.since)
        self.assertEqual(SyncMutation.objects.count(), before)


# ============================================================ summary


class SummaryTests(TestCase):
    def setUp(self):
        self.user = make_user("sum_user")

    def test_nulls_before_first_sync(self):
        out = services.summary(user=self.user)
        self.assertEqual(out["batches"], 0)
        self.assertEqual(out["pending"], 0)
        self.assertIsNone(out["last_sync"])
        self.assertIsNotNone(out["reason"])

    def test_no_completed_batch_keeps_last_sync_null(self):
        services.register_batch(user=self.user, client_batch_id="b1",
                                mutations=[mutation("m1")])
        out = services.summary(user=self.user)
        self.assertEqual(out["batches"], 1)
        self.assertEqual(out["pending"], 1)
        self.assertIsNone(out["last_sync"])

    def test_counts_after_completion(self):
        batch, _, _ = services.register_batch(
            user=self.user, client_batch_id="b1",
            mutations=[mutation("m1"), mutation("m2")])
        services.record_result(user=self.user, batch_id=batch.pk, client_mutation_id="m1",
                               result_status=201)
        services.record_result(user=self.user, batch_id=batch.pk, client_mutation_id="m2",
                               result_status=400)
        services.complete_batch(user=self.user, batch_id=batch.pk)
        out = services.summary(user=self.user)
        self.assertEqual(out["applied"], 1)
        self.assertEqual(out["failures"], 1)
        self.assertEqual(out["pending"], 0)


# ============================================================ serializers


class SerializerTests(TestCase):
    def setUp(self):
        self.user = make_user("ser_user")
        self.batch, _, _ = services.register_batch(
            user=self.user, client_batch_id="b1",
            mutations=[mutation("m1", payload={"note": "spread the secret"})])

    def test_mutation_serializer_never_exposes_payload(self):
        m = SyncMutation.objects.get(client_mutation_id="m1")
        data = SyncMutationSerializer(m).data
        self.assertNotIn("payload", data)
        self.assertNotIn("spread the secret", str(data))

    def test_result_label_values(self):
        m = SyncMutation.objects.get(client_mutation_id="m1")
        self.assertEqual(SyncMutationSerializer(m).data["result_label"], "pending")
        services.record_result(user=self.user, batch_id=self.batch.pk, client_mutation_id="m1",
                               result_status=200)
        m.refresh_from_db()
        self.assertEqual(SyncMutationSerializer(m).data["result_label"], "applied")


# ============================================================ HTTP: batches


class BatchApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = make_user("api_user")
        self.client = client_for(self.user)

    def test_anonymous_cannot_register(self):
        resp = APIClient().post(BATCHES, {"client_batch_id": "x", "mutations": []}, format="json")
        self.assertEqual(resp.status_code, 401)

    def test_register_returns_201_with_batch_and_pending(self):
        resp = register(self.client, "b1", [mutation("m1")])
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data["batch"]["client_batch_id"], "b1")
        self.assertEqual(resp.data["pending"], ["m1"])
        self.assertEqual(resp.data["already_applied"], [])

    def test_reregister_is_200_and_same_batch(self):
        resp = register(self.client, "b1", [mutation("m1")])
        pk = resp.data["batch"]["id"]
        again = register(self.client, "b1", [mutation("m1"), mutation("m2")])
        self.assertEqual(again.status_code, 200, again.data)
        self.assertEqual(again.data["batch"]["id"], pk)
        self.assertEqual(SyncBatch.objects.count(), 1)

    def test_invalid_method_is_400(self):
        resp = register(self.client, "b1", [mutation("m1", method="GET")])
        self.assertEqual(resp.status_code, 400, resp.data)
        self.assertFalse(resp.data["success"])

    def test_missing_batch_id_is_400(self):
        resp = self.client.post(BATCHES, {"mutations": []}, format="json")
        self.assertEqual(resp.status_code, 400, resp.data)

    def test_empty_mutations_allowed(self):
        resp = register(self.client, "b1", [])
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data["pending"], [])

    def test_body_payload_is_stored_but_not_returned(self):
        resp = register(self.client, "b1", [mutation("m1", payload={"note": "keep me private"})])
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertNotIn("keep me private", str(resp.data))
        self.assertEqual(SyncMutation.objects.get(client_mutation_id="m1").payload["note"],
                         "keep me private")

    def test_list_returns_only_my_batches(self):
        register(self.client, "b1", [mutation("m1")])
        other = client_for(make_user("api_other"))
        register(other, "o1", [mutation("o1m")])
        resp = self.client.get(BATCHES)
        ids = {row["client_batch_id"] for row in resp.data["results"]}
        self.assertEqual(ids, {"b1"})

    def test_retrieve_detail_includes_mutations_without_payload(self):
        resp = register(self.client, "b1", [mutation("m1", payload={"note": "secret"})])
        pk = resp.data["batch"]["id"]
        detail = self.client.get(f"{BATCHES}{pk}/")
        self.assertEqual(detail.status_code, 200, detail.data)
        self.assertEqual(len(detail.data["mutations"]), 1)
        self.assertNotIn("payload", str(detail.data))
        self.assertNotIn("secret", str(detail.data))

    def test_cannot_retrieve_another_users_batch(self):
        resp = register(self.client, "b1", [mutation("m1")])
        pk = resp.data["batch"]["id"]
        other = client_for(make_user("api_other2"))
        detail = other.get(f"{BATCHES}{pk}/")
        self.assertEqual(detail.status_code, 404)

    def test_list_and_detail_flag_ownership(self):
        resp = register(self.client, "b1", [mutation("m1")])
        pk = resp.data["batch"]["id"]
        detail = self.client.get(f"{BATCHES}{pk}/")
        self.assertTrue(detail.data["is_mine"])
        self.assertTrue(detail.data["can_manage"])


# ============================================================ HTTP: result / complete


class ResultAndCompleteApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = make_user("rc_user")
        self.client = client_for(self.user)
        resp = register(self.client, "b1", [mutation("m1"), mutation("m2")])
        self.pk = resp.data["batch"]["id"]

    def test_record_result_200(self):
        resp = result(self.client, self.pk, "m1", 201, ref="7")
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data["result_status"], 201)
        self.assertEqual(resp.data["result_ref"], "7")

    def test_record_result_anonymous_401(self):
        resp = APIClient().post(f"{BATCHES}{self.pk}/mutations/m1/result/",
                                {"result_status": 201}, format="json")
        self.assertEqual(resp.status_code, 401)

    def test_record_result_bad_status_400(self):
        resp = result(self.client, self.pk, "m1", status="oops")
        self.assertEqual(resp.status_code, 400, resp.data)

    def test_record_result_unknown_mutation_404(self):
        resp = result(self.client, self.pk, "nope", 201)
        self.assertEqual(resp.status_code, 404)

    def test_record_result_cross_user_404(self):
        other = client_for(make_user("rc_other"))
        resp = result(other, self.pk, "m1", 201)
        self.assertEqual(resp.status_code, 404)

    def test_another_user_cannot_complete(self):
        other = client_for(make_user("rc_other2"))
        resp = other.post(f"{BATCHES}{self.pk}/complete/", {}, format="json")
        self.assertEqual(resp.status_code, 404)

    def test_complete_flips_status(self):
        result(self.client, self.pk, "m1", 200)
        result(self.client, self.pk, "m2", 200)
        resp = self.client.post(f"{BATCHES}{self.pk}/complete/", {}, format="json")
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data["status"], "completed")


# ============================================================ HTTP: pending/changes/summary


class FeedAndSummaryApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = make_user("feed_api_user")
        self.client = client_for(self.user)

    def test_pending_endpoint(self):
        register(self.client, "b1", [mutation("m1", resource="tasks")])
        resp = self.client.get(PENDING)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 1)

    def test_pending_filters_by_resource(self):
        register(self.client, "b1", [mutation("m1", resource="tasks"),
                                     mutation("m2", resource="crops")])
        resp = self.client.get(PENDING + "?resource=crops")
        self.assertEqual([r["client_mutation_id"] for r in resp.data["results"]], ["m2"])

    def test_changes_requires_since(self):
        resp = self.client.get(CHANGES)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data["error"]["code"], "invalid_since")

    def test_changes_rejects_garbage_since(self):
        resp = self.client.get(CHANGES + "?since=nonsense")
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(resp.data["success"])

    def test_changes_returns_own_rows(self):
        task = FarmTask.objects.create(farmer=self.user, title="Feed me",
                                       due_date=timezone.localdate())
        since = (timezone.now() - timedelta(hours=1)).isoformat()
        resp = self.client.get(f"{CHANGES}?since={since}&resources=tasks")
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertIn(task.pk, {i["id"] for i in resp.data["results"]})

    def test_changes_never_leaks_other_farmer(self):
        other = make_user("feed_api_other")
        FarmTask.objects.create(farmer=other, title="Their private note",
                                due_date=timezone.localdate())
        since = (timezone.now() - timedelta(hours=1)).isoformat()
        resp = self.client.get(f"{CHANGES}?since={since}")
        labels = [i["label"] for i in resp.data["results"]]
        self.assertNotIn("Their private note", labels)

    def test_changes_reports_limit(self):
        since = (timezone.now() - timedelta(hours=1)).isoformat()
        resp = self.client.get(f"{CHANGES}?since={since}")
        self.assertEqual(resp.data["limit"], 200)

    def test_summary_endpoint(self):
        resp = self.client.get(SUMMARY)
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.data["last_sync"])
        self.assertEqual(resp.data["batches"], 0)

    def test_anonymous_cannot_read_feed(self):
        resp = APIClient().get(CHANGES + "?since=2026-01-01T00:00:00Z")
        self.assertEqual(resp.status_code, 401)
