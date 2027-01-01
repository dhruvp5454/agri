"""Tests for the AI Kisan assistant (Feature 7).

Provenance is the thing under test: an answer must be labelled either "ai" (a real
provider reply) or "fallback" (the curated offline knowledge base), and a configured
provider that fails must surface as HTTP 502 rather than a silent knowledge-base answer.
"""
import io
import json
import urllib.error
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from ai_engine.assistant import knowledge, provider
from assistant.models import Conversation, Message
from assistant.services import build_farm_context, default_language

CHAT_URL = "/api/v1/assistant/chat/"
CONVERSATIONS_URL = "/api/v1/assistant/conversations/"
YELLOW_LEAVES = "cotton leaves are turning yellow from the bottom"


def make_client(username="rama"):
    user = User.objects.create_user(username, f"{username}@example.com", "StrongPass!234")
    client = APIClient()
    client.force_authenticate(user)
    return client, user


class ChatAuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_chat_requires_authentication(self):
        res = self.client.post(CHAT_URL, {"message": YELLOW_LEAVES}, format="json")
        self.assertEqual(res.status_code, 401)

    def test_conversation_list_requires_authentication(self):
        self.assertEqual(self.client.get(CONVERSATIONS_URL).status_code, 401)


class FallbackChatTests(TestCase):
    """No AI key configured -> offline knowledge base, clearly labelled."""

    def setUp(self):
        cache.clear()  # the chat throttle scope survives other tests in this process
        self.client, self.user = make_client()

    def test_fallback_reply_is_labelled_and_persisted(self):
        with mock.patch.object(provider, "is_configured", return_value=False):
            res = self.client.post(CHAT_URL, {"message": YELLOW_LEAVES}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["success"])
        self.assertEqual(res.data["mode"], "fallback")
        self.assertFalse(res.data["ai_configured"])
        self.assertEqual(res.data["model"], "")
        self.assertTrue(res.data["reply"].startswith(knowledge.FALLBACK_PREFIX))
        self.assertEqual(res.data["knowledge_entry"], "micronutrients")

        thread = Conversation.objects.get(pk=res.data["conversation_id"])
        self.assertEqual(thread.farmer, self.user)
        messages = list(thread.messages.order_by("id"))
        self.assertEqual([m.role for m in messages], ["user", "assistant"])
        self.assertEqual(messages[0].content, YELLOW_LEAVES)
        self.assertEqual(messages[0].mode, "human")
        self.assertEqual(messages[1].mode, "fallback")
        self.assertEqual(messages[1].knowledge_entry, "micronutrients")
        self.assertEqual(messages[1].provider_model, "")

    def test_conversation_title_comes_from_first_question(self):
        with mock.patch.object(provider, "is_configured", return_value=False):
            res = self.client.post(CHAT_URL, {"message": YELLOW_LEAVES}, format="json")
        self.assertEqual(Conversation.objects.get(pk=res.data["conversation_id"]).title,
                         YELLOW_LEAVES)

    def test_reusing_conversation_id_appends_to_the_same_thread(self):
        with mock.patch.object(provider, "is_configured", return_value=False):
            first = self.client.post(CHAT_URL, {"message": "how to prepare vermicompost"},
                                     format="json")
            second = self.client.post(
                CHAT_URL,
                {"message": "how often should I irrigate wheat",
                 "conversation_id": first.data["conversation_id"]},
                format="json",
            )
        self.assertEqual(second.data["conversation_id"], first.data["conversation_id"])
        thread = Conversation.objects.get(pk=first.data["conversation_id"])
        self.assertEqual(thread.messages.count(), 4)

    def test_unmatched_question_returns_generic_guidance_not_a_guess(self):
        with mock.patch.object(provider, "is_configured", return_value=False):
            res = self.client.post(CHAT_URL, {"message": "xyzzy plugh 42"}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["knowledge_entry"], "")
        self.assertIn("could not match", res.data["reply"])

    def test_blank_or_short_message_is_rejected(self):
        for body in ({"message": "   "}, {"message": "a"}, {}):
            with self.subTest(body=body):
                res = self.client.post(CHAT_URL, body, format="json")
                self.assertEqual(res.status_code, 400)
                self.assertFalse(res.data["success"])
                self.assertIn("message", res.data["error"]["errors"])

    def test_message_over_length_limit_is_rejected(self):
        res = self.client.post(CHAT_URL, {"message": "a" * 4001}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_another_farmers_conversation_id_is_rejected(self):
        other_client, other_user = make_client("gopal")
        with mock.patch.object(provider, "is_configured", return_value=False):
            mine = other_client.post(CHAT_URL, {"message": YELLOW_LEAVES}, format="json")
            res = self.client.post(
                CHAT_URL,
                {"message": "and again", "conversation_id": mine.data["conversation_id"]},
                format="json",
            )
        self.assertEqual(res.status_code, 400)
        self.assertIn("conversation_id", res.data["error"]["errors"])


class AiModeChatTests(TestCase):
    """A key is configured -> the provider answer is stored, not a knowledge-base text."""

    def setUp(self):
        cache.clear()
        self.client, self.user = make_client()

    def test_ai_reply_records_provider_model(self):
        with mock.patch.object(provider, "is_configured", return_value=True), \
             mock.patch.object(provider, "chat", return_value="Apply 20 kg N per acre now.") as chat:
            res = self.client.post(CHAT_URL, {"message": YELLOW_LEAVES}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["mode"], "ai")
        self.assertTrue(res.data["ai_configured"])
        self.assertEqual(res.data["reply"], "Apply 20 kg N per acre now.")
        self.assertEqual(res.data["model"], provider.get_model())
        answer = Message.objects.get(pk=res.data["message_id"])
        self.assertEqual(answer.mode, "ai")
        self.assertEqual(answer.provider_model, provider.get_model())
        self.assertEqual(answer.knowledge_entry, "")
        self.assertTrue(chat.called)

    def test_previous_turns_are_sent_as_history(self):
        with mock.patch.object(provider, "is_configured", return_value=True), \
             mock.patch.object(provider, "chat", return_value="Noted.") as chat:
            first = self.client.post(CHAT_URL, {"message": YELLOW_LEAVES}, format="json")
            self.client.post(CHAT_URL,
                             {"message": "should I spray neem oil",
                              "conversation_id": first.data["conversation_id"]},
                             format="json")
        sent = chat.call_args_list[1].args[0]
        self.assertEqual([turn["role"] for turn in sent],
                         ["user", "assistant", "user"])
        self.assertEqual(sent[0]["content"], YELLOW_LEAVES)

    def test_farm_context_is_included_only_when_asked(self):
        from farms.models import Farm

        Farm.objects.create(owner=self.user, name="Ram Nagar", area="3.5",
                            soil_type="black", location="Betul", district="Betul",
                            state="Maharashtra")
        with mock.patch.object(provider, "is_configured", return_value=True), \
             mock.patch.object(provider, "chat", return_value="Okay") as chat:
            self.client.post(CHAT_URL, {"message": "what next", "farm_context": True},
                             format="json")
            self.client.post(CHAT_URL, {"message": "what next"}, format="json")
        self.assertIn("Ram Nagar", chat.call_args_list[0].kwargs["farm_context"])
        self.assertEqual(chat.call_args_list[1].kwargs["farm_context"], "")

    def test_provider_failure_returns_502_and_keeps_the_question(self):
        boom = provider.AssistantProviderError("Provider rate limit hit", status_code=429)
        with mock.patch.object(provider, "is_configured", return_value=True), \
             mock.patch.object(provider, "chat", side_effect=boom):
            res = self.client.post(CHAT_URL, {"message": YELLOW_LEAVES}, format="json")
        self.assertEqual(res.status_code, 502)
        self.assertEqual(res.data["error"]["code"], "ai_provider_unavailable")
        self.assertTrue(res.data["error"]["errors"]["retry_recommended"])
        self.assertEqual(res.data["error"]["errors"]["upstream_status"], 429)
        self.assertIn("retry", res.data["error"]["message"].lower())
        self.assertEqual(Message.objects.filter(role="assistant").count(), 0)
        self.assertEqual(Message.objects.filter(role="user").count(), 1)

    def test_non_retryable_provider_failure_is_flagged(self):
        boom = provider.AssistantProviderError("Invalid API key", status_code=401,
                                               retryable=False)
        with mock.patch.object(provider, "is_configured", return_value=True), \
             mock.patch.object(provider, "chat", side_effect=boom):
            res = self.client.post(CHAT_URL, {"message": YELLOW_LEAVES}, format="json")
        self.assertEqual(res.status_code, 502)
        self.assertFalse(res.data["error"]["errors"]["retry_recommended"])


class ConversationAccessTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client, self.user = make_client()
        self.other, self.other_user = make_client("gopal")
        with mock.patch.object(provider, "is_configured", return_value=False):
            self.chat = self.client.post(CHAT_URL, {"message": YELLOW_LEAVES}, format="json")
            self.other_chat = self.other.post(CHAT_URL, {"message": "hello there farmer"},
                                              format="json")

    def test_list_only_returns_own_conversations(self):
        with mock.patch.object(provider, "is_configured", return_value=False):
            self.client.post(CHAT_URL, {"message": YELLOW_LEAVES}, format="json")
        res = self.client.get(CONVERSATIONS_URL)
        self.assertEqual(res.status_code, 200)
        ids = [row["id"] for row in res.data["results"]]
        self.assertIn(self.chat.data["conversation_id"], ids)
        self.assertNotIn(self.other_chat.data["conversation_id"], ids)

    def test_list_reports_message_count_and_last_message(self):
        res = self.client.get(CONVERSATIONS_URL)
        row = next(r for r in res.data["results"]
                   if r["id"] == self.chat.data["conversation_id"])
        self.assertEqual(row["message_count"], 2)
        self.assertEqual(row["last_message"]["role"], "assistant")
        self.assertEqual(row["last_message"]["mode"], "fallback")

    def test_messages_are_chronological_and_owner_only(self):
        res = self.client.get(
            f"/api/v1/assistant/conversations/{self.chat.data['conversation_id']}/messages/")
        self.assertEqual(res.status_code, 200)
        rows = res.data["results"] if isinstance(res.data, dict) else res.data
        self.assertEqual([row["role"] for row in rows], ["user", "assistant"])
        denied = self.other.get(
            f"/api/v1/assistant/conversations/{self.chat.data['conversation_id']}/messages/")
        self.assertEqual(denied.status_code, 404)

    def test_delete_removes_thread_and_messages(self):
        cid = self.chat.data["conversation_id"]
        res = self.client.delete(f"/api/v1/assistant/conversations/{cid}/")
        self.assertEqual(res.status_code, 204)
        self.assertFalse(Conversation.objects.filter(pk=cid).exists())
        self.assertFalse(Message.objects.filter(conversation_id=cid).exists())

    def test_cannot_delete_another_farmers_thread(self):
        cid = self.chat.data["conversation_id"]
        res = self.other.delete(f"/api/v1/assistant/conversations/{cid}/")
        self.assertEqual(res.status_code, 404)
        self.assertTrue(Conversation.objects.filter(pk=cid).exists())


class OfflineKnowledgeBaseTests(TestCase):
    def test_entries_are_unique_and_answerable(self):
        ids = knowledge.entry_ids()
        self.assertGreaterEqual(len(ids), 15)
        self.assertEqual(len(ids), len(set(ids)))
        for entry in knowledge.KNOWLEDGE:
            self.assertTrue(entry.question.strip())
            self.assertGreater(len(entry.answer.strip()), 80)

    def test_every_entry_is_reachable_and_prefixes_its_answer(self):
        for entry in knowledge.KNOWLEDGE:
            with self.subTest(entry=entry.id):
                answer, matched = knowledge.answer_for(entry.phrases[0])
                self.assertEqual(matched, entry.id)
                self.assertTrue(answer.startswith(knowledge.FALLBACK_PREFIX))
                self.assertIn(entry.answer, answer)


# ---------------------------------------------------------------------------
# The classes below cover the *transport* layer: the real urllib call the provider
# makes, its request shape and each of its failure modes. Everything above mocks
# provider.chat; nothing above would notice a broken URL, header or timeout.
# ---------------------------------------------------------------------------
AI_KEY = override_settings(OPENAI_API_KEY="sk-test-123", OPENAI_MODEL="gpt-4o-mini",
                           OPENAI_BASE_URL="https://api.openai.com/v1", AI_REQUEST_TIMEOUT=5)
NO_KEY = override_settings(OPENAI_API_KEY="")


def completion(reply="Top-dress 20 kg N per acre and check drainage first."):
    return {"choices": [{"message": {"role": "assistant", "content": reply}}]}


class FakeHTTPResponse:
    """Minimal stand-in for the context manager urllib returns."""

    def __init__(self, payload):
        self._body = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class ProviderTransportTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client, self.user = make_client("karan")

    @AI_KEY
    def test_real_http_call_shape_and_reply_mode(self):
        with mock.patch("ai_engine.assistant.provider.urllib.request.urlopen",
                        return_value=FakeHTTPResponse(completion())) as urlopen:
            res = self.client.post(CHAT_URL, {"message": YELLOW_LEAVES}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["mode"], "ai")
        self.assertTrue(res.data["reply"].startswith("Top-dress 20 kg N"))

        request_obj = urlopen.call_args[0][0]
        self.assertEqual(request_obj.get_method(), "POST")
        self.assertEqual(request_obj.full_url, "https://api.openai.com/v1/chat/completions")
        self.assertEqual(request_obj.headers["Authorization"], "Bearer sk-test-123")
        self.assertIn("application/json", request_obj.headers.values())
        payload = json.loads(request_obj.data.decode("utf-8"))
        self.assertEqual(payload["model"], "gpt-4o-mini")
        self.assertIn("AgriSathi", payload["messages"][0]["content"])
        self.assertEqual(payload["messages"][-1],
                         {"role": "user", "content": YELLOW_LEAVES})
        # timeout comes from settings.AI_REQUEST_TIMEOUT
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 5)

    @AI_KEY
    def test_timeout_or_dns_failure_becomes_clean_502(self):
        with self.assertLogs("ai_engine.assistant.provider", level="WARNING"), \
             mock.patch("ai_engine.assistant.provider.urllib.request.urlopen",
                        side_effect=urllib.error.URLError("timed out")):
            res = self.client.post(CHAT_URL, {"message": "Any idea about my maize?"}, format="json")
        self.assertEqual(res.status_code, 502)
        self.assertEqual(res.data["error"]["code"], "ai_provider_unavailable")
        self.assertIn("retry", res.data["error"]["message"].lower())
        self.assertTrue(res.data["error"]["errors"]["retry_recommended"])
        # Question kept, no fabricated assistant turn.
        thread = Conversation.objects.get(farmer=self.user)
        self.assertEqual(list(thread.messages.values_list("role", flat=True)), ["user"])

    @AI_KEY
    def test_http_error_status_is_reported(self):
        error = urllib.error.HTTPError(
            "https://api.openai.com/v1/chat/completions", 429, "Too Many Requests", {},
            io.BytesIO(b'{"error": {"message": "rate limited"}}'),
        )
        with self.assertLogs("ai_engine.assistant.provider", level="WARNING"), \
             mock.patch("ai_engine.assistant.provider.urllib.request.urlopen", side_effect=error):
            res = self.client.post(CHAT_URL, {"message": "Fungal attack in chilli?"}, format="json")
        self.assertEqual(res.status_code, 502)
        self.assertIn("429", res.data["error"]["message"])

    @AI_KEY
    def test_unparsable_and_empty_bodies_are_rejected_not_guessed(self):
        with mock.patch("ai_engine.assistant.provider.urllib.request.urlopen",
                        return_value=FakeHTTPResponse({"choices": []})):
            empty = self.client.post(CHAT_URL, {"message": "Price today?"}, format="json")
        self.assertEqual(empty.status_code, 502)

        with mock.patch("ai_engine.assistant.provider.urllib.request.urlopen",
                        side_effect=lambda *a, **k: _BadBodyResponse()):
            bad = self.client.post(CHAT_URL, {"message": "Price today?"}, format="json")
        self.assertEqual(bad.status_code, 502)

    @NO_KEY
    def test_no_http_call_happens_without_a_key(self):
        with mock.patch("ai_engine.assistant.provider.urllib.request.urlopen") as urlopen:
            res = self.client.post(CHAT_URL, {"message": "What is drip irrigation?"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["mode"], "fallback")
        self.assertFalse(urlopen.called)


class _BadBodyResponse:
    def read(self):
        return b"<html>not json</html>"

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class ProviderConfigurationTests(TestCase):
    @NO_KEY
    def test_is_configured_false_and_message_available_locally(self):
        self.assertFalse(provider.is_configured())
        reply, entry_id = knowledge.answer_for("how do I start drip irrigation")
        self.assertEqual(entry_id, "drip")
        self.assertTrue(reply.startswith(knowledge.FALLBACK_PREFIX))

    @AI_KEY
    def test_endpoint_and_timeout_helpers(self):
        self.assertTrue(provider.is_configured())
        self.assertEqual(provider.get_base_url(), "https://api.openai.com/v1")
        self.assertEqual(provider.get_model(), "gpt-4o-mini")
        self.assertEqual(provider.get_timeout(), 5)

    @override_settings(OPENAI_BASE_URL="https://gateway.example.com/v1/")
    def test_trailing_slash_is_normalised(self):
        self.assertEqual(provider.get_base_url(), "https://gateway.example.com/v1")

    def test_system_prompt_hedges_and_refers_to_local_expert(self):
        prompt = provider.build_system_prompt("Farm: 3 acre black soil", language="gu")
        self.assertIn("Gujarati", prompt)
        self.assertIn("Farm: 3 acre black soil", prompt)
        self.assertIn("Express uncertainty", prompt)
        self.assertIn("agriculture officer", prompt.lower())
        self.assertIn("Never present a guess", prompt)

    def test_history_is_trimmed_to_the_documented_window(self):
        turns = [{"role": "user" if i % 2 else "assistant", "content": f"m{i}"}
                 for i in range(provider.MAX_MESSAGES + 6)]
        kept = provider._history_to_messages(turns)
        self.assertEqual(len(kept), provider.MAX_MESSAGES)
        self.assertTrue(all(t["role"] in ("user", "assistant") for t in kept))


class FarmContextTests(TestCase):
    def setUp(self):
        self.client, self.user = make_client("mahesh")
        _, self.other_user = make_client("suresh")

    def test_context_lists_own_farms_and_active_crops_only(self):
        from crops.models import Crop
        from farms.models import Farm

        farm = Farm.objects.create(owner=self.user, name="Khet One", location="Betul",
                                   district="Betul", state="Madhya Pradesh", area="3.500",
                                   area_unit="acre", soil_type="black",
                                   irrigation_method="borewell")
        Crop.objects.create(farm=farm, crop_name="Cotton", variety="Bt-2", season="kharif",
                            status="active")
        Crop.objects.create(farm=farm, crop_name="Wheat", season="rabi", status="harvested")
        Farm.objects.create(owner=self.other_user, name="Not yours", location="Nagpur",
                            area="2.000")

        context = build_farm_context(self.user)
        self.assertIn("Khet One", context)
        self.assertIn("Cotton", context)
        self.assertIn("black", context)
        self.assertNotIn("Wheat", context)
        self.assertNotIn("Not yours", context)

    def test_context_empty_for_farmer_without_farms(self):
        _, outsider = make_client("homeless")
        self.assertEqual(build_farm_context(outsider), "")
        self.assertEqual(default_language(self.user), Conversation.Language.EN)

    def test_profile_language_is_used_for_new_threads(self):
        profile = getattr(self.user, "profile", None)
        if profile is not None:
            profile.preferred_language = "hi"
            profile.save()
        with mock.patch.object(provider, "is_configured", return_value=False):
            res = self.client.post(CHAT_URL, {"message": "MITI kaise sudharein"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        thread = Conversation.objects.get(pk=res.data["conversation_id"])
        self.assertEqual(thread.language, default_language(self.user))
