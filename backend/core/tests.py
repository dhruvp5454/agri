from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient


class SecretKeyIsolationTests(TestCase):
    """Each install must sign its own tokens, so a stale token cannot leak across checkouts."""

    def test_secret_key_is_not_a_shared_placeholder(self):
        from django.conf import settings

        placeholders = {
            "",
            "change-me-to-a-long-random-string",
            "django-insecure-dev-only-key-change-me-in-production",
        }
        self.assertNotIn(settings.SECRET_KEY, placeholders)
        self.assertGreaterEqual(len(settings.SECRET_KEY), 40)


class ServiceRootTests(TestCase):
    """Port 8000 has no homepage, but it must say so instead of a bare 404."""

    def test_json_signpost_for_api_clients(self):
        res = APIClient().get("/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "application/json")

    def test_html_signpost_points_at_the_web_app(self):
        res = APIClient().get("/", HTTP_ACCEPT="text/html")
        self.assertEqual(res.status_code, 200)
        self.assertIn("AgriSathi API is running", res.content.decode())
        self.assertIn("http://localhost:5173", res.content.decode())

    def test_api_version_root_answers(self):
        res = APIClient().get("/api/v1/")
        self.assertEqual(res.status_code, 200)

    def test_unknown_path_still_404s(self):
        self.assertEqual(APIClient().get("/does-not-exist/").status_code, 404)


class IntegrationStatusTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")

    def test_requires_authentication(self):
        res = APIClient().get("/api/v1/system/integrations/")
        self.assertEqual(res.status_code, 401)

    def test_reports_configured_flags_as_booleans(self):
        client = APIClient()
        client.force_authenticate(self.user)
        res = client.get("/api/v1/system/integrations/")
        self.assertEqual(res.status_code, 200, res.data)
        integrations = res.data["integrations"]
        for key in ("ai_assistant", "crop_model", "disease_model", "weather", "market_data"):
            self.assertIn(key, integrations)
            self.assertIsInstance(integrations[key]["configured"], bool)
        self.assertEqual(res.data["database"], "sqlite3")

    def test_assistant_reports_offline_mode_without_api_key(self):
        client = APIClient()
        client.force_authenticate(self.user)
        res = client.get("/api/v1/system/integrations/")
        assistant = res.data["integrations"]["ai_assistant"]
        if not assistant["configured"]:
            self.assertEqual(assistant["mode"], "offline-knowledge-base")
            self.assertEqual(assistant["missing_variable"], "OPENAI_API_KEY")
