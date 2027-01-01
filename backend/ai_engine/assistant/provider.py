"""Optional external chat-model provider for the farming assistant.

Uses `settings.OPENAI_API_KEY` with any OpenAI-compatible endpoint
(`settings.OPENAI_BASE_URL`, default https://api.openai.com/v1) and stdlib
`urllib.request` only - no extra dependency is added to the project.

Behaviour:
    * `is_configured()` is False when no key is set; the assistant then answers from
      `ai_engine/assistant/knowledge.py` and labels those replies `mode="fallback"`.
    * Any failure while calling the provider raises `AssistantProviderError`, which the
      API layer turns into a clean HTTP 502 with retry guidance. Nothing here ever
      crashes the request or silently returns a made-up answer.
"""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any, Iterable, Mapping

from django.conf import settings

logger = logging.getLogger(__name__)

LANGUAGE_NAMES = {"en": "English", "hi": "Hindi", "gu": "Gujarati", "mr": "Marathi"}

SYSTEM_PROMPT = """\
You are AgriSathi's farming assistant for smallholder farmers in India.

Scope: crop selection, soil health and fertility, manure/fertiliser doses, irrigation and
water management, pest and disease integrated pest management (IPM), crop rotation,
sowing/harvest calendar, seed selection, post-harvest handling and farm record keeping.

Rules you must follow:
1. Reply in the language the farmer writes in. Support English, Hindi (Devanagari),
   Gujarati and Marathi; keep technical names (crop, product, disease) clear and, where
   helpful, add the local name in brackets.
2. Be practical and specific: rates per acre/hectare, timings, and simple steps a farmer
   can do. Prefer low-cost and locally available options first, then purchased inputs.
3. Express uncertainty honestly. If the information given is not enough (soil test values,
   growth stage, rainfall, variety, region), say exactly what is missing and ask one or two
   focused questions instead of guessing.
4. Never present a guess as a laboratory or field-confirmed result. For disease or pest
   diagnosis, give likely causes and say a local agriculture officer, KVK or plant clinic
   should confirm on-site before the farmer spends money on chemicals.
5. Safety: respect label doses and pre-harvest intervals for pesticides, recommend PPE,
   never suggest restricted/illegal active ingredients, and never advise a dose that could
   burn crops or soil.
6. Do not invent government scheme names, prices or subsidy amounts. If asked, tell the
   farmer to verify with the nearest Krishi Vigyan Kendra or the official portal.
7. Keep answers short enough to read on a phone: a direct answer first, then 3-5 bullet
   steps. Avoid jargon and marketing language.
""".rstrip()

MAX_CONTEXT_CHARS = 4000
MAX_MESSAGES = 20


class AssistantProviderError(Exception):
    """The external AI provider could not produce an answer. Maps to HTTP 502."""

    def __init__(self, message: str, status_code: int | None = None, retryable: bool = True):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.retryable = retryable


def get_api_key() -> str:
    return (getattr(settings, "OPENAI_API_KEY", "") or "").strip()


def is_configured() -> bool:
    """False when no key is configured - the assistant stays on the knowledge base."""
    return bool(get_api_key())


def get_model() -> str:
    return (getattr(settings, "OPENAI_MODEL", "") or "gpt-4o-mini").strip()


def get_base_url() -> str:
    return (getattr(settings, "OPENAI_BASE_URL", "") or "https://api.openai.com/v1").rstrip("/")


def get_timeout() -> int:
    return int(getattr(settings, "AI_REQUEST_TIMEOUT", 30) or 30)


def build_system_prompt(farm_context: str = "", language: str = "en") -> str:
    prompt = SYSTEM_PROMPT
    if language in LANGUAGE_NAMES and language != "en":
        prompt += (
            f"\n\nThe farmer's saved preferred language is {LANGUAGE_NAMES[language]}. "
            f"Answer in {LANGUAGE_NAMES[language]} unless they write in another language."
        )
    context = (farm_context or "").strip()
    if context:
        prompt += "\n\nKnown farm context (use it if relevant, do not invent more):\n" + context[:MAX_CONTEXT_CHARS]
    return prompt


def _history_to_messages(messages: Iterable[Mapping[str, Any]]) -> list[dict[str, str]]:
    cleaned: list[dict[str, str]] = []
    for item in messages:
        role = str(item.get("role") or "").strip()
        content = str(item.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            cleaned.append({"role": role, "content": content})
    return cleaned[-MAX_MESSAGES:]


def chat(messages: Iterable[Mapping[str, Any]], farm_context: str = "",
         language: str = "en") -> str:
    """Send the conversation to the provider and return the assistant text.

    Raises `AssistantProviderError` on missing key, transport failure, non-2xx status,
    unparseable body or an empty completion.
    """
    api_key = get_api_key()
    if not api_key:
        raise AssistantProviderError("No AI provider key is configured.", status_code=None)

    payload = {
        "model": get_model(),
        "temperature": 0.4,
        "max_tokens": 700,
        "messages": [
            {"role": "system", "content": build_system_prompt(farm_context, language)},
            *_history_to_messages(messages),
        ],
    }
    request = urllib.request.Request(
        f"{get_base_url()}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=get_timeout()) as response:
            body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:  # pragma: no cover - best effort
            pass
        retryable = exc.code in (408, 409, 425, 429, 500, 502, 503, 504)
        logger.warning("AI provider returned HTTP %s: %s", exc.code, detail)
        raise AssistantProviderError(
            f"The AI provider replied with HTTP {exc.code}.", status_code=exc.code,
            retryable=retryable,
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning("AI provider unreachable: %s", exc)
        raise AssistantProviderError(
            "Could not reach the AI provider (network timeout or DNS/connectivity failure).",
            retryable=True,
        ) from exc

    try:
        data = json.loads(body)
    except ValueError as exc:
        raise AssistantProviderError(
            f"The AI provider returned a response we could not read ({exc})."
        ) from exc

    choices = data.get("choices") or []
    if not choices:
        raise AssistantProviderError("The AI provider returned no answer.", retryable=True)
    content = ((choices[0] or {}).get("message") or {}).get("content") or ""
    content = content.strip()
    if not content:
        raise AssistantProviderError(
            "The AI provider returned an empty answer. Please try again.", retryable=True
        )
    return content
