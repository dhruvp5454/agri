"""Assistant orchestration: conversation handling, farm context, provider vs knowledge base.

Decision rules (kept honest and visible to the client through `mode`):
    * `provider.is_configured()` (an AI key set)  -> real AI reply, `mode="ai"`.
      Any provider failure raises `AssistantUpstreamError` -> HTTP 502 with retry advice;
      we never quietly pass a knowledge-base answer off as an AI answer.
    * no key configured                          -> curated offline knowledge base,
      `mode="fallback"`, answer text prefixed with "[Offline knowledge base - not AI-generated]".

Farmer messages are stored with `mode="human"` so a question can never be mistaken for a
generated answer, whichever way the reply came from.
"""
from __future__ import annotations

from typing import Any

from ai_engine.assistant import knowledge, provider
from assistant.models import Conversation, Message

CONTEXT_FARMS_LIMIT = 6
CONTEXT_CROPS_LIMIT = 12


class AssistantUpstreamError(Exception):
    """The configured AI provider failed. Maps to a clean HTTP 502."""

    def __init__(self, message: str, retryable: bool = True, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        self.retryable = retryable
        self.status_code = status_code


def default_language(user) -> str:
    profile = getattr(user, "profile", None)
    language = getattr(profile, "preferred_language", None)
    return language if language in dict(Conversation.Language.choices) else Conversation.Language.EN


def build_farm_context(user) -> str:
    """Short, factual summary of the farmer's own farms/crops for the system prompt."""
    from crops.models import Crop
    from farms.models import Farm

    farms = list(
        Farm.objects.filter(owner=user)
        .order_by("-updated_at")[:CONTEXT_FARMS_LIMIT]
        .values_list("name", "location", "district", "state", "area", "area_unit",
                     "soil_type", "irrigation_method")
    )
    if not farms:
        return ""

    lines = ["Farmer's registered farms (self-reported, not soil-test verified):"]
    for name, location, district, state, area, unit, soil, irrigation in farms:
        pieces = [f"- {name}"]
        place = ", ".join(part for part in (location, district, state) if part)
        if place:
            pieces.append(f"at {place}")
        if area:
            pieces.append(f"{area} {unit or 'acre'}")
        if soil:
            pieces.append(f"soil {soil}")
        if irrigation:
            pieces.append(f"irrigation {irrigation}")
        lines.append(" ".join(pieces))

    crops = (
        Crop.objects.filter(farm__owner=user, status__in=[Crop.Status.ACTIVE, Crop.Status.PLANNED])
        .select_related("farm")
        .order_by("-created_at")[:CONTEXT_CROPS_LIMIT]
    )
    if crops:
        lines.append("Current/planned crops:")
        for crop in crops:
            detail = ", ".join(
                part for part in (
                    crop.crop_name,
                    f"({crop.variety})" if crop.variety else "",
                    crop.season,
                    f"on {crop.farm.name}",
                    f"planted {crop.planted_date}" if crop.planted_date else "",
                    crop.status,
                ) if part
            )
            lines.append(f"- {detail}")
    return "\n".join(lines)


def conversation_history(conversation: Conversation) -> list[dict[str, str]]:
    return [
        {"role": message.role, "content": message.content}
        for message in conversation.messages.order_by("created_at", "id")
    ][-provider.MAX_MESSAGES:]


def get_or_create_conversation(user, conversation: Conversation | None, first_message: str,
                               language: str | None = None) -> Conversation:
    if conversation is not None:
        return conversation
    title = first_message.strip().splitlines()[0][:80] if first_message.strip() else "New chat"
    return Conversation.objects.create(
        farmer=user, title=title, language=language or default_language(user)
    )


def respond(user, message_text: str, conversation: Conversation | None = None,
            include_farm_context: bool = False, language: str | None = None) -> dict[str, Any]:
    """Answer one farmer message and persist both turns."""
    thread = get_or_create_conversation(user, conversation, message_text, language)
    question = Message.objects.create(
        conversation=thread, role=Message.Role.USER, content=message_text,
        mode=Message.Mode.HUMAN,
    )

    context = build_farm_context(user) if include_farm_context else ""
    history = conversation_history(thread)  # includes the question just stored

    if provider.is_configured():
        try:
            reply_text = provider.chat(history, farm_context=context, language=thread.language)
        except provider.AssistantProviderError as exc:
            # The question stays in history; the client gets a clean 502 to retry.
            raise AssistantUpstreamError(
                exc.message, retryable=exc.retryable, status_code=exc.status_code
            ) from exc
        mode = Message.Mode.AI
        entry_id = ""
        model_name = provider.get_model()
    else:
        reply_text, entry_id = knowledge.answer_for(message_text)
        mode = Message.Mode.FALLBACK
        model_name = ""

    answer = Message.objects.create(
        conversation=thread, role=Message.Role.ASSISTANT, content=reply_text, mode=mode,
        knowledge_entry=entry_id or "", provider_model=model_name,
    )
    thread.save(update_fields=["title", "updated_at"])  # touch updated_at for ordering
    return {
        "conversation": thread,
        "question": question,
        "answer": answer,
        "reply": reply_text,
        "mode": mode,
        "knowledge_entry": entry_id or "",
        "model": model_name,
    }
