from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from notifications.models import Notification
from rest_framework.test import APIClient

from community.models import Like, Post, PostReport, Reply


class CommunityBaseTest(TestCase):
    def setUp(self):
        cache.clear()
        self.anon = APIClient()
        self.asker = User.objects.create_user("asker", "a@example.com", "StrongPass!234")
        self.answerer = User.objects.create_user("answerer", "b@example.com", "StrongPass!234")
        self.neighbour = User.objects.create_user("neighbour", "n@example.com", "StrongPass!234")
        self.mod = User.objects.create_user(
            "moderator", "m@example.com", "StrongPass!234", is_staff=True
        )
        self.asker_client = self.auth(self.asker)
        self.answerer_client = self.auth(self.answerer)
        self.neighbour_client = self.auth(self.neighbour)
        self.mod_client = self.auth(self.mod)

        self.post = Post.objects.create(
            author=self.asker,
            title="Yellow leaves on my cotton after the rain",
            content="Which deficiency should I suspect and what do I correct it with?",
            category="question",
            crop="cotton",
        )

    @staticmethod
    def auth(user):
        client = APIClient()
        client.force_authenticate(user)
        return client


class FeedReadTests(CommunityBaseTest):
    def test_anonymous_can_read_posts(self):
        res = self.anon.get("/api/v1/community/posts/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["count"], 1)
        self.assertFalse(res.data["results"][0]["is_liked_by_me"])

    def test_anonymous_can_read_replies(self):
        Reply.objects.create(post=self.post, author=self.answerer, content="Check zinc, soil test first.")
        res = self.anon.get(f"/api/v1/community/posts/{self.post.id}/replies/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 1)

    def test_retrieve_increments_views_and_search_filters(self):
        before = self.anon.get(f"/api/v1/community/posts/{self.post.id}/").data["views"]
        res = self.anon.get(f"/api/v1/community/posts/{self.post.id}/")
        self.assertEqual(res.data["views"], before + 1)

        self.post.refresh_from_db()
        self.assertEqual(self.post.views, before + 1)

        hit = self.anon.get("/api/v1/community/posts/?search=deficiency")
        self.assertEqual(hit.data["count"], 1)
        miss = self.anon.get("/api/v1/community/posts/?search=maize")
        self.assertEqual(miss.data["count"], 0)

    def test_category_crop_and_ordering_filters(self):
        second = Post.objects.create(
            author=self.neighbour, title="Mandi rate for cotton", content="What did you get?",
            category="price_discussion", crop="cotton",
        )
        Post.objects.filter(pk=second.pk).update(likes_count=5, views=9)

        res = self.anon.get("/api/v1/community/posts/?category=question&crop=cotton")
        self.assertEqual([p["id"] for p in res.data["results"]], [self.post.id])

        res = self.anon.get("/api/v1/community/posts/?ordering=-likes")
        self.assertEqual([p["id"] for p in res.data["results"]], [second.id, self.post.id])

        res = self.anon.get("/api/v1/community/posts/?ordering=views")
        self.assertEqual([p["id"] for p in res.data["results"]], [self.post.id, second.id])


class LikeTests(CommunityBaseTest):
    def test_like_toggle_creates_and_removes_like_and_keeps_count(self):
        url = f"/api/v1/community/posts/{self.post.id}/like/"
        first = self.answerer_client.post(url)
        self.assertEqual(first.status_code, 200, first.data)
        self.assertTrue(first.data["liked"])
        self.assertEqual(first.data["likes_count"], 1)
        self.post.refresh_from_db()
        self.assertEqual(self.post.likes_count, 1)
        self.assertEqual(Like.objects.filter(user=self.answerer, post=self.post).count(), 1)

        second = self.answerer_client.post(url)
        self.assertFalse(second.data["liked"])
        self.assertEqual(second.data["likes_count"], 0)
        self.post.refresh_from_db()
        self.assertEqual(self.post.likes_count, 0)
        self.assertEqual(Like.objects.count(), 0)

    def test_like_requires_authentication(self):
        res = self.anon.post(f"/api/v1/community/posts/{self.post.id}/like/")
        self.assertIn(res.status_code, (401, 403))

    def test_is_liked_by_me_reflects_requesting_user(self):
        self.answerer_client.post(f"/api/v1/community/posts/{self.post.id}/like/")
        res = self.asker_client.get(f"/api/v1/community/posts/{self.post.id}/")
        self.assertFalse(res.data["is_liked_by_me"])
        res = self.answerer_client.get(f"/api/v1/community/posts/{self.post.id}/")
        self.assertTrue(res.data["is_liked_by_me"])


class OwnershipTests(CommunityBaseTest):
    def test_anonymous_cannot_create_post(self):
        res = self.anon.post(
            "/api/v1/community/posts/",
            {"title": "Question", "content": "Please help me", "category": "question"},
            format="json",
        )
        self.assertIn(res.status_code, (401, 403))

    def test_authenticated_user_can_create_and_edit_own_post(self):
        res = self.neighbour_client.post(
            "/api/v1/community/posts/",
            {"title": "Borewell salinity", "content": "TWS 3 dS/m on my wheat.", "category": "question"},
            format="json",
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["author"], "neighbour")
        res = self.neighbour_client.patch(
            f"/api/v1/community/posts/{res.data['id']}/", {"crop": "wheat"}, format="json"
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["crop"], "wheat")

    def test_other_users_cannot_edit_or_delete_a_post(self):
        res = self.neighbour_client.patch(
            f"/api/v1/community/posts/{self.post.id}/", {"title": "Hijacked"}, format="json"
        )
        self.assertEqual(res.status_code, 403)
        res = self.neighbour_client.delete(f"/api/v1/community/posts/{self.post.id}/")
        self.assertEqual(res.status_code, 403)
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, "Yellow leaves on my cotton after the rain")

    def test_non_staff_cannot_pin_or_remove_via_api(self):
        res = self.asker_client.patch(
            f"/api/v1/community/posts/{self.post.id}/", {"is_pinned": True}, format="json"
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.post.refresh_from_db()
        self.assertFalse(self.post.is_pinned)  # field ignored for non-staff

        res = self.mod_client.patch(
            f"/api/v1/community/posts/{self.post.id}/", {"is_pinned": True}, format="json"
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["is_pinned"])


class ModerationTests(CommunityBaseTest):
    def test_removed_post_hides_body_from_others(self):
        self.mod_client.patch(
            f"/api/v1/community/posts/{self.post.id}/", {"is_removed": True}, format="json"
        )
        res = self.anon.get(f"/api/v1/community/posts/{self.post.id}/")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("deficiency", res.data["content"])
        self.assertFalse(res.data["can_view_body"])

        res = self.answerer_client.get("/api/v1/community/posts/")
        self.assertNotIn("deficiency", res.data["results"][0]["content"])

        res = self.asker_client.get(f"/api/v1/community/posts/{self.post.id}/")
        self.assertTrue(res.data["can_view_body"])
        self.assertIn("deficiency", res.data["content"])

    def test_replies_closed_on_removed_post(self):
        self.mod_client.patch(
            f"/api/v1/community/posts/{self.post.id}/", {"is_removed": True}, format="json"
        )
        res = self.answerer_client.post(
            f"/api/v1/community/posts/{self.post.id}/replies/",
            {"content": "A reply that should not land."},
            format="json",
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Reply.objects.count(), 0)

    def test_report_is_stored_for_moderation(self):
        res = self.neighbour_client.post(
            f"/api/v1/community/posts/{self.post.id}/report/",
            {"reason": "This post advertises an unregistered pesticide."},
            format="json",
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(PostReport.objects.filter(post=self.post).count(), 1)
        self.assertEqual(res.data["reports_on_post"], 1)

        res = self.answerer_client.post(
            f"/api/v1/community/posts/{self.post.id}/report/",
            {"reason": "Same complaint from a second farmer."},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["reports_on_post"], 2)

    def test_short_report_reason_rejected(self):
        res = self.neighbour_client.post(
            f"/api/v1/community/posts/{self.post.id}/report/", {"reason": "bad"}, format="json"
        )
        self.assertEqual(res.status_code, 400)


class ReplyAndAcceptTests(CommunityBaseTest):
    def test_reply_creation_notifies_post_author(self):
        res = self.answerer_client.post(
            f"/api/v1/community/posts/{self.post.id}/replies/",
            {"content": "Get a leaf analysis; zinc deficiency looks like this."},
            format="json",
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["author"], "answerer")
        self.assertFalse(res.data["is_accepted_answer"])
        self.assertTrue(
            Notification.objects.filter(user=self.asker, title__icontains="New reply").exists()
        )

    def test_self_reply_does_not_notify(self):
        self.asker_client.post(
            f"/api/v1/community/posts/{self.post.id}/replies/",
            {"content": "Update: leaf analysis came back normal."},
            format="json",
        )
        self.assertFalse(Notification.objects.filter(user=self.asker).exists())

    def test_reply_requires_authentication(self):
        res = self.anon.post(
            f"/api/v1/community/posts/{self.post.id}/replies/", {"content": "Hello"}, format="json"
        )
        self.assertIn(res.status_code, (401, 403))

    def test_reply_author_cannot_accept_their_own_reply(self):
        reply = Reply.objects.create(post=self.post, author=self.answerer, content="Soil test.")
        accept_url = f"/api/v1/community/replies/{reply.id}/accept/"
        res = self.answerer_client.post(accept_url)
        self.assertEqual(res.status_code, 403)
        reply.refresh_from_db()
        self.assertFalse(reply.is_accepted_answer)

        res = self.neighbour_client.post(accept_url)
        self.assertEqual(res.status_code, 403)

    def test_post_author_can_accept_and_only_one_answer_stays_accepted(self):
        first = Reply.objects.create(post=self.post, author=self.answerer, content="Zinc.")
        second = Reply.objects.create(post=self.post, author=self.neighbour, content="Nitrogen.")
        res = self.asker_client.post(f"/api/v1/community/replies/{first.id}/accept/")
        self.assertEqual(res.status_code, 200, res.data)
        first.refresh_from_db()
        self.assertTrue(first.is_accepted_answer)

        res = self.asker_client.post(f"/api/v1/community/replies/{second.id}/accept/")
        self.assertEqual(res.status_code, 200)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertFalse(first.is_accepted_answer)
        self.assertTrue(second.is_accepted_answer)
        self.assertTrue(
            Notification.objects.filter(user=self.neighbour, title__icontains="accepted").exists()
        )

    def test_staff_can_accept_and_unaccept(self):
        reply = Reply.objects.create(post=self.post, author=self.answerer, content="Zinc.")
        res = self.mod_client.post(f"/api/v1/community/replies/{reply.id}/accept/")
        self.assertEqual(res.status_code, 200)
        reply.refresh_from_db()
        self.assertTrue(reply.is_accepted_answer)

        res = self.mod_client.post(
            f"/api/v1/community/replies/{reply.id}/accept/", {"accepted": False}, format="json"
        )
        self.assertEqual(res.status_code, 200)
        reply.refresh_from_db()
        self.assertFalse(reply.is_accepted_answer)

    def test_has_accepted_answer_filter(self):
        Reply.objects.create(post=self.post, author=self.answerer, content="Zinc.",
                             is_accepted_answer=True)
        other = Post.objects.create(author=self.neighbour, title="Other", content="Body text here",
                                    category="general")
        res = self.anon.get("/api/v1/community/posts/?has_accepted_answer=1")
        self.assertEqual([p["id"] for p in res.data["results"]], [self.post.id])
        self.assertNotIn(other.id, [p["id"] for p in res.data["results"]])
