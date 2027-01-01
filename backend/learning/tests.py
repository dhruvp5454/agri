from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from learning.models import Article, Bookmark

BODY = (
    "# Field notes\n\n"
    "Sample the root zone after the previous crop is removed and before the next sowing. "
    "Mix several sub-samples in a clean bucket and submit the composite sample labelled with "
    "the field number."
)


class LearningBaseTest(TestCase):
    def setUp(self):
        cache.clear()  # keep DRF throttle counters out of the way between tests
        self.anon = APIClient()
        self.farmer = User.objects.create_user("farmer", "f@example.com", "StrongPass!234")
        self.other = User.objects.create_user("other", "o@example.com", "StrongPass!234")
        self.staff = User.objects.create_user(
            "editor", "e@example.com", "StrongPass!234", is_staff=True
        )
        self.farmer_client = APIClient()
        self.farmer_client.force_authenticate(self.farmer)
        self.staff_client = APIClient()
        self.staff_client.force_authenticate(self.staff)

        self.soil = Article.objects.create(
            title="Reading Your Soil Health Card", category="soil",
            body_markdown=BODY + " Composite sub-sampling keeps the lab result honest.",
            language="en", difficulty="beginner", source_reference="https://icar.org.in/",
        )
        self.pest = Article.objects.create(
            title="Scout First Spray Later", category="pest_management",
            body_markdown=BODY + " Walk the four corners of the field before deciding to spray.",
            crop="cotton", language="en", difficulty="intermediate",
        )
        self.hindi = Article.objects.create(
            title="फसल अवशेष प्रबंधन", category="sustainable_farming",
            body_markdown=BODY + " अवशेष जलाने से मिट्टी की जैविक कार्बन घटती है.",
            language="hi", difficulty="beginner",
        )
        self.draft = Article.objects.create(
            title="Unpublished Draft", category="economics", body_markdown=BODY, published=False
        )


class PublicReadTests(LearningBaseTest):
    def test_anonymous_can_list_published_articles(self):
        res = self.anon.get("/api/v1/learning/articles/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["count"], 3)
        titles = [a["title"] for a in res.data["results"]]
        self.assertNotIn("Unpublished Draft", titles)

    def test_staff_can_see_unpublished(self):
        res = self.staff_client.get("/api/v1/learning/articles/?include_unpublished=1")
        self.assertEqual(res.data["count"], 4)

    def test_retrieve_increments_views(self):
        before = self.anon.get(f"/api/v1/learning/articles/{self.soil.id}/").data["views"]
        res = self.anon.get(f"/api/v1/learning/articles/{self.soil.id}/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["views"], before + 1)
        self.soil.refresh_from_db()
        self.assertEqual(self.soil.views, before + 1)

    def test_filters_combine(self):
        res = self.anon.get("/api/v1/learning/articles/?category=pest_management&crop=cotton&difficulty=intermediate")
        self.assertEqual([a["id"] for a in res.data["results"]], [self.pest.id])
        res = self.anon.get("/api/v1/learning/articles/?language=hi&category=sustainable_farming")
        self.assertEqual([a["id"] for a in res.data["results"]], [self.hindi.id])
        res = self.anon.get("/api/v1/learning/articles/?category=soil&language=mr")
        self.assertEqual(res.data["count"], 0)

    def test_search_covers_title_and_body(self):
        res = self.anon.get("/api/v1/learning/articles/?search=Scout")
        self.assertEqual([a["id"] for a in res.data["results"]], [self.pest.id])
        res = self.anon.get("/api/v1/learning/articles/?search=keeps the lab result honest")
        self.assertEqual([a["id"] for a in res.data["results"]], [self.soil.id])


class ArticleWriteTests(LearningBaseTest):
    def payload(self, **overrides):
        data = {
            "title": "Irrigation at Critical Stages",
            "category": "irrigation",
            "body_markdown": BODY,
            "crop": "wheat",
            "language": "en",
            "difficulty": "intermediate",
            "source_reference": "https://icar.org.in/",
            "published": True,
        }
        data.update(overrides)
        return data

    def test_non_staff_cannot_create_article(self):
        res = self.farmer_client.post("/api/v1/learning/articles/", self.payload(), format="json")
        self.assertEqual(res.status_code, 403)
        self.assertFalse(Article.objects.filter(title="Irrigation at Critical Stages").exists())

    def test_anonymous_cannot_create_article(self):
        res = self.anon.post("/api/v1/learning/articles/", self.payload(), format="json")
        self.assertIn(res.status_code, (401, 403))

    def test_staff_create_sets_slug_and_author(self):
        res = self.staff_client.post("/api/v1/learning/articles/", self.payload(), format="json")
        self.assertEqual(res.status_code, 201, res.data)
        article = Article.objects.get(title="Irrigation at Critical Stages")
        self.assertEqual(article.slug, "irrigation-at-critical-stages")
        self.assertEqual(article.author, self.staff)

    def test_slug_stays_unique_when_title_repeats(self):
        self.staff_client.post("/api/v1/learning/articles/", self.payload(), format="json")
        res = self.staff_client.post(
            "/api/v1/learning/articles/", self.payload(difficulty="advanced"), format="json"
        )
        self.assertEqual(res.status_code, 201, res.data)
        slugs = set(Article.objects.values_list("slug", flat=True))
        self.assertEqual(len(slugs), Article.objects.count())
        self.assertIn("irrigation-at-critical-stages-2", slugs)

    def test_update_title_regenerates_slug(self):
        article = Article.objects.get(pk=self.soil.id)
        res = self.staff_client.patch(
            f"/api/v1/learning/articles/{article.id}/", {"title": "Soil Health Card Basics"},
            format="json",
        )
        self.assertEqual(res.status_code, 200, res.data)
        article.refresh_from_db()
        self.assertEqual(article.slug, "soil-health-card-basics")

    def test_short_body_rejected(self):
        res = self.staff_client.post(
            "/api/v1/learning/articles/", self.payload(body_markdown="Too short."), format="json"
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("body_markdown", res.data["error"]["errors"])


class BookmarkTests(LearningBaseTest):
    def test_anonymous_cannot_bookmark(self):
        res = self.anon.post(f"/api/v1/learning/articles/{self.soil.id}/bookmark/")
        self.assertIn(res.status_code, (401, 403))

    def test_bookmark_toggle_creates_then_removes(self):
        url = f"/api/v1/learning/articles/{self.soil.id}/bookmark/"
        first = self.farmer_client.post(url)
        self.assertEqual(first.status_code, 200, first.data)
        self.assertTrue(first.data["bookmarked"])
        self.assertEqual(Bookmark.objects.filter(user=self.farmer, article=self.soil).count(), 1)

        second = self.farmer_client.post(url)
        self.assertEqual(second.status_code, 200)
        self.assertFalse(second.data["bookmarked"])
        self.assertEqual(Bookmark.objects.filter(user=self.farmer, article=self.soil).count(), 0)

    def test_bookmark_list_shows_only_own(self):
        Bookmark.objects.create(user=self.farmer, article=self.soil)
        Bookmark.objects.create(user=self.other, article=self.pest)
        res = self.farmer_client.get("/api/v1/learning/bookmarks/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["article"]["id"], self.soil.id)
        self.assertTrue(res.data["results"][0]["article"]["is_bookmarked"])

    def test_is_bookmarked_flag_refers_to_requesting_user(self):
        Bookmark.objects.create(user=self.other, article=self.soil)
        res = self.farmer_client.get(f"/api/v1/learning/articles/{self.soil.id}/")
        self.assertFalse(res.data["is_bookmarked"])
        res = self.other_client().get(f"/api/v1/learning/articles/{self.soil.id}/")
        self.assertTrue(res.data["is_bookmarked"])

    def other_client(self):
        client = APIClient()
        client.force_authenticate(self.other)
        return client


class SeedCommandTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_seed_creates_useful_articles(self):
        call_command("seed_learning")
        articles = list(Article.objects.filter(published=True))
        self.assertGreaterEqual(len(articles), 8)
        for article in articles:
            self.assertTrue(article.body_markdown.startswith("#"), article.title)
            self.assertIn(article.category, dict(Article.Category.choices))
            self.assertGreaterEqual(len(article.body_markdown), 400)

    def test_seed_cites_official_extension_sources(self):
        call_command("seed_learning")
        seeded = Article.objects.exclude(source_reference="")
        self.assertGreaterEqual(seeded.count(), 8)
        for article in seeded:
            self.assertTrue(article.source_reference.startswith("https://"), article.title)

    def test_seed_is_idempotent(self):
        call_command("seed_learning")
        first = Article.objects.count()
        call_command("seed_learning")
        self.assertEqual(Article.objects.count(), first)
