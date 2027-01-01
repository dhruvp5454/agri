import re

from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import AccountDeletionRequest, FarmerProfile


class AuthApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_register_creates_user_and_profile(self):
        res = self.client.post("/api/v1/auth/register/", {
            "username": "rama", "email": "rama@example.com",
            "password": "StrongPass!234", "password_confirm": "StrongPass!234",
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(FarmerProfile.objects.filter(user__username="rama").exists())

    def test_register_rejects_duplicate_username(self):
        User.objects.create_user("rama", "a@b.com", "StrongPass!234")
        res = self.client.post("/api/v1/auth/register/", {
            "username": "rama", "email": "other@example.com",
            "password": "StrongPass!234", "password_confirm": "StrongPass!234",
        }, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.data["success"])

    def test_register_rejects_password_mismatch(self):
        res = self.client.post("/api/v1/auth/register/", {
            "username": "sita", "email": "s@example.com",
            "password": "StrongPass!234", "password_confirm": "Different!234",
        }, format="json")
        self.assertEqual(res.status_code, 400)

    def test_login_returns_tokens_and_me_requires_auth(self):
        User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        res = self.client.post("/api/v1/auth/login/", {
            "username": "rama", "password": "StrongPass!234"}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertIn("access", res.data)
        self.assertEqual(res.data.get("user", {}).get("username", ""), "rama")

        anon = self.client.get("/api/v1/auth/me/")
        self.assertEqual(anon.status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        me = self.client.get("/api/v1/auth/me/")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["username"], "rama")

    def test_bad_login_fails(self):
        User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        res = self.client.post("/api/v1/auth/login/", {
            "username": "rama", "password": "wrong"}, format="json")
        self.assertEqual(res.status_code, 401)

    def test_refresh_token_of_deleted_account_is_401_not_500(self):
        """Regression: SimpleJWT lets this lookup raise DoesNotExist (not an APIException)."""
        from rest_framework_simplejwt.tokens import RefreshToken

        user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        token = str(RefreshToken.for_user(user))
        user.delete()
        res = self.client.post(
            "/api/v1/auth/token/refresh/", {"refresh": token}, format="json")
        self.assertEqual(res.status_code, 401, res.data)
        self.assertFalse(res.data["success"])
        self.assertIn("no longer exists", res.data["error"]["message"])

    def test_profile_update_persists(self):
        user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.client.force_authenticate(user)
        res = self.client.patch("/api/v1/auth/profile/", {
            "full_name": "Rama Patel", "phone": "9876543210",
            "location": "Anand", "state": "Gujarat",
            "preferred_language": "gu", "farming_experience_years": 12,
        }, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        profile = FarmerProfile.objects.get(user=user)
        self.assertEqual(profile.preferred_language, "gu")
        self.assertEqual(profile.completion_percent, 100)


class PasswordLifecycleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("rama", "rama@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_change_requires_current_password(self):
        res = self.client.post("/api/v1/auth/password/change/", {
            "current_password": "WrongPass!234",
            "new_password": "AnotherPass!234",
            "new_password_confirm": "AnotherPass!234",
        }, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("StrongPass!234"))

    def test_change_rejects_mismatched_confirmation(self):
        res = self.client.post("/api/v1/auth/password/change/", {
            "current_password": "StrongPass!234",
            "new_password": "AnotherPass!234",
            "new_password_confirm": "DifferentPass!234",
        }, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("StrongPass!234"))

    def test_change_updates_password_and_ends_sessions(self):
        old_refresh = str(RefreshToken.for_user(self.user))
        res = self.client.post("/api/v1/auth/password/change/", {
            "current_password": "StrongPass!234",
            "new_password": "AnotherPass!234",
            "new_password_confirm": "AnotherPass!234",
        }, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertGreaterEqual(res.data["tokens_revoked"], 1)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("AnotherPass!234"))

        anon = APIClient()
        refreshed = anon.post("/api/v1/auth/token/refresh/",
                              {"refresh": old_refresh}, format="json")
        self.assertEqual(refreshed.status_code, 401, refreshed.data)

        login = anon.post("/api/v1/auth/login/", {
            "username": "rama", "password": "AnotherPass!234"}, format="json")
        self.assertEqual(login.status_code, 200, login.data)

    def test_change_requires_auth(self):
        anon = APIClient()
        res = anon.post("/api/v1/auth/password/change/", {
            "current_password": "StrongPass!234",
            "new_password": "AnotherPass!234",
            "new_password_confirm": "AnotherPass!234",
        }, format="json")
        self.assertEqual(res.status_code, 401)

    def test_reset_request_for_unknown_email_is_generic_and_sends_nothing(self):
        anon = APIClient()
        res = anon.post("/api/v1/auth/password-reset/",
                        {"email": "nobody@example.com"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["success"])
        self.assertEqual(len(mail.outbox), 0)

    def test_reset_link_changes_password_once(self):
        anon = APIClient()
        old_refresh = str(RefreshToken.for_user(self.user))
        res = anon.post("/api/v1/auth/password-reset/",
                        {"email": "rama@example.com"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(len(mail.outbox), 1)
        match = re.search(r"[?&]uid=([^&\s]+)&token=([^\s]+)", mail.outbox[0].body)
        self.assertIsNotNone(match, mail.outbox[0].body)
        uid, token = match.groups()

        confirm = anon.post("/api/v1/auth/password-reset/confirm/", {
            "uid": uid, "token": token,
            "new_password": "ResetPass!234",
            "new_password_confirm": "ResetPass!234",
        }, format="json")
        self.assertEqual(confirm.status_code, 200, confirm.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("ResetPass!234"))

        reused = anon.post("/api/v1/auth/password-reset/confirm/", {
            "uid": uid, "token": token,
            "new_password": "ThirdPass!234",
            "new_password_confirm": "ThirdPass!234",
        }, format="json")
        self.assertEqual(reused.status_code, 400, reused.data)
        self.assertEqual(reused.data["error"]["code"], "invalid_reset_link")

        refreshed = anon.post("/api/v1/auth/token/refresh/",
                              {"refresh": old_refresh}, format="json")
        self.assertEqual(refreshed.status_code, 401, refreshed.data)

    def test_reset_confirm_rejects_bad_token(self):
        anon = APIClient()
        res = anon.post("/api/v1/auth/password-reset/confirm/", {
            "uid": "bogus", "token": "bogus",
            "new_password": "ResetPass!234",
            "new_password_confirm": "ResetPass!234",
        }, format="json")
        self.assertEqual(res.status_code, 400, res.data)
        self.assertEqual(res.data["error"]["code"], "invalid_reset_link")

    def test_logout_blacklists_the_supplied_refresh_token(self):
        refresh = str(RefreshToken.for_user(self.user))
        res = self.client.post("/api/v1/auth/logout/", {"refresh": refresh}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        anon = APIClient()
        refreshed = anon.post("/api/v1/auth/token/refresh/",
                              {"refresh": refresh}, format="json")
        self.assertEqual(refreshed.status_code, 401, refreshed.data)

    def test_logout_tolerates_garbage_refresh(self):
        res = self.client.post("/api/v1/auth/logout/",
                               {"refresh": "not-a-token"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["success"])


class AccountClosureTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("rama", "rama@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.valid = {"password": "StrongPass!234", "confirmation": "DELETE",
                      "reason": "Moving away"}

    def test_requires_password_and_typed_word(self):
        bad_password = self.client.post(
            "/api/v1/auth/account/deletion-request/",
            {**self.valid, "password": "WrongPass!234"}, format="json")
        self.assertEqual(bad_password.status_code, 400, bad_password.data)

        bad_word = self.client.post(
            "/api/v1/auth/account/deletion-request/",
            {**self.valid, "confirmation": "yes please"}, format="json")
        self.assertEqual(bad_word.status_code, 400, bad_word.data)
        self.assertEqual(AccountDeletionRequest.objects.count(), 0)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_request_marks_account_and_revokes_tokens(self):
        refresh = str(RefreshToken.for_user(self.user))
        res = self.client.post("/api/v1/auth/account/deletion-request/",
                               self.valid, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["request"]["status"], "pending")
        profile = FarmerProfile.objects.get(user=self.user)
        self.assertEqual(profile.account_state, FarmerProfile.AccountState.DELETION_REQUESTED)

        anon = APIClient()
        refreshed = anon.post("/api/v1/auth/token/refresh/",
                              {"refresh": refresh}, format="json")
        self.assertEqual(refreshed.status_code, 401, refreshed.data)

    def test_repeat_request_is_idempotent_and_get_reports_it(self):
        first = self.client.post("/api/v1/auth/account/deletion-request/",
                                 self.valid, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        second = self.client.post("/api/v1/auth/account/deletion-request/",
                                  self.valid, format="json")
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(AccountDeletionRequest.objects.count(), 1)

        # force_authenticate reuses one User instance, so its cached reverse profile
        # would hide the update; JWT auth loads a fresh user for every real request.
        self.client.force_authenticate(User.objects.get(pk=self.user.pk))
        status = self.client.get("/api/v1/auth/account/deletion-request/")
        self.assertEqual(status.status_code, 200, status.data)
        self.assertEqual(status.data["request"]["status"], "pending")
        self.assertEqual(status.data["account_state"], "deletion_requested")

    def test_withdraw_restores_active_then_404s(self):
        self.client.post("/api/v1/auth/account/deletion-request/", self.valid, format="json")
        res = self.client.delete("/api/v1/auth/account/deletion-request/")
        self.assertEqual(res.status_code, 200, res.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)
        profile = FarmerProfile.objects.get(user=self.user)
        self.assertEqual(profile.account_state, FarmerProfile.AccountState.ACTIVE)
        self.assertEqual(
            AccountDeletionRequest.objects.get(user=self.user).status,
            AccountDeletionRequest.Status.WITHDRAWN,
        )

        again = self.client.delete("/api/v1/auth/account/deletion-request/")
        self.assertEqual(again.status_code, 404, again.data)
        self.assertEqual(again.data["error"]["code"], "no_pending_request")


class ThemePreferenceTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("rama", "rama@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_theme_preference_persists_and_is_returned_by_me(self):
        res = self.client.patch("/api/v1/auth/profile/",
                                {"theme_preference": "dark"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(FarmerProfile.objects.get(user=self.user).theme_preference, "dark")

        self.client.force_authenticate(User.objects.get(pk=self.user.pk))
        me = self.client.get("/api/v1/auth/me/")
        self.assertEqual(me.status_code, 200, me.data)
        self.assertEqual(me.data["profile"]["theme_preference"], "dark")

    def test_invalid_theme_preference_is_rejected(self):
        res = self.client.patch("/api/v1/auth/profile/",
                                {"theme_preference": "neon"}, format="json")
        self.assertEqual(res.status_code, 400, res.data)
