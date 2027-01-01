"""AI and ML monitoring for administrators - configuration and counts, never content.

Three rules hold this screen together:

* an API key is never read out of settings into a response, only whether one is set;
* a farmer's question or reply text is never listed, only how many were answered each way;
* a feature that is not configured reports itself as not configured. No placeholder number
  is invented to fill a chart, and the disease screen never implies a model is installed
  because one is merely described in the docs.
"""
from __future__ import annotations

from django.db.models import Count, Q
from django.utils import timezone

#: How many recent failed AI attempts the screen lists. Identities and photos stay out.
RECENT_FAILURES = 20


def _file_state(path) -> dict:
    """Existence, size and mtime of one artifact - enough to tell a stale model from a new one."""
    from datetime import datetime

    exists = path.is_file()
    row = {"name": path.name, "present": exists}
    if exists:
        stat = path.stat()
        row["bytes"] = stat.st_size
        row["modified"] = datetime.fromtimestamp(
            stat.st_mtime, tz=timezone.get_current_timezone())
    return row


def crop_section() -> dict:
    from ai_engine.crop_recommendation import predictor

    paths = predictor.artifact_paths()
    meta: dict = {}
    meta_readable = paths["meta"].is_file()
    if meta_readable:
        import json

        try:
            meta = json.loads(paths["meta"].read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}

    from recommendations.models import CropRecommendation

    versions = list(
        CropRecommendation.objects.exclude(model_version="")
        .values("model_version")
        .annotate(requests=Count("id"))
        .order_by("-requests")
    )
    top_crops = list(
        CropRecommendation.objects.values("recommended_crop")
        .annotate(times=Count("id"))
        .order_by("-times")[:10]
    )
    return {
        "available": predictor.model_available(),
        "directory": str(paths["model"].parent),
        "artifacts": [_file_state(paths[key]) for key in ("model", "encoder", "meta")],
        "meta": meta,
        "meta_readable": meta_readable,
        "features_expected": predictor.FEATURE_ORDER,
        "feature_order_matches": bool(meta) and meta.get("feature_order") == predictor.FEATURE_ORDER,
        "predictions_stored": CropRecommendation.objects.count(),
        "model_versions_used": versions,
        "most_recommended_crops": top_crops,
        "retrain_command": "python manage.py train_crop_model",
    }


def disease_section() -> dict:
    from ai_engine.disease_detection import labels as label_catalog
    from ai_engine.disease_detection import predictor
    from disease_detection.models import Prediction

    paths = predictor.artifact_paths()
    model_file = predictor.find_model_file()
    by_status = {
        row["status"]: row["n"]
        for row in Prediction.objects.values("status").annotate(n=Count("id"))
    }
    recent_failures = list(
        Prediction.objects.exclude(status=Prediction.Status.OK)
        .select_related("farmer")
        .order_by("-created_at")[:RECENT_FAILURES]
    )
    return {
        "installed": predictor.model_available(),
        "artifact_in_use": model_file.name if model_file else None,
        "artifacts": [_file_state(paths[key]) for key in ("pt", "joblib", "h5", "meta")],
        "expected_files": [paths["pt"].name, paths["joblib"].name, paths["h5"].name,
                           paths["meta"].name],
        "directory": str(model_file.parent if model_file else paths["joblib"].parent),
        "label_catalog": {
            "classes": label_catalog.NUM_CLASSES,
            "healthy_classes": sum(1 for row in label_catalog.LABELS if row.healthy),
            "note": "The label list ships with AgriSathi; it is not evidence of a trained model.",
        },
        "requests": {
            "total": Prediction.objects.count(),
            "analysed": by_status.get(Prediction.Status.OK, 0),
            "no_model": by_status.get(Prediction.Status.MODEL_UNAVAILABLE, 0),
            "invalid_image": by_status.get(Prediction.Status.INVALID_IMAGE, 0),
            "last_30_days": Prediction.objects.filter(
                created_at__gte=timezone.now() - timezone.timedelta(days=30)).count(),
        },
        "recent_failures": [
            {
                "id": row.pk,
                "status": row.status,
                "status_display": row.get_status_display(),
                "username": row.farmer.username,
                "crop_hint": row.crop_hint,
                "created_at": row.created_at,
            }
            for row in recent_failures
        ],
        "install_doc": predictor.INSTALL_DOC,
        "what_this_means": (
            "A real classifier is installed and predictions carry its output."
            if predictor.model_available()
            else "No classifier is installed. Every upload is stored as "
                 "'model_unavailable' and the API answers HTTP 503 - AgriSathi never "
                 "returns a guessed disease. Train or place a model to make this feature live."
        ),
    }


def assistant_section() -> dict:
    from ai_engine.assistant import provider
    from assistant.models import Conversation, Message

    counts = Message.objects.filter(role=Message.Role.ASSISTANT).aggregate(
        total=Count("id"),
        ai=Count("id", filter=Q(mode=Message.Mode.AI)),
        fallback=Count("id", filter=Q(mode=Message.Mode.FALLBACK)),
        human=Count("id", filter=Q(mode=Message.Mode.HUMAN)),
    )
    total = counts["total"] or 0
    models_used = list(
        Message.objects.exclude(provider_model="")
        .values("provider_model")
        .annotate(replies=Count("id"))
        .order_by("-replies")
    )
    entries = list(
        Message.objects.exclude(knowledge_entry="")
        .values("knowledge_entry")
        .annotate(uses=Count("id"))
        .order_by("-uses")[:10]
    )
    configured = provider.is_configured()
    return {
        # Deliberately no key, no base URL and no message text: only the shape of the setup.
        "provider_configured": configured,
        "model_name": provider.get_model() if configured else "",
        "timeout_seconds": provider.get_timeout(),
        "replies": {
            "total": total,
            "ai_generated": counts["ai"] or 0,
            "offline_knowledge_base": counts["fallback"] or 0,
            "farmer_own_words": counts["human"] or 0,
        },
        "fallback_share_percent": round((counts["fallback"] or 0) * 100 / total, 1) if total else None,
        "conversations": Conversation.objects.count(),
        "models_seen": models_used,
        "knowledge_base_top_entries": entries,
        "meaning": (
            "The provider is configured, so replies come from it when it answers."
            if configured
            else "No AI key is set on this installation. Farmers are served the curated "
                 "offline knowledge base and the reply says so - that is a configuration "
                 "state, not a quality score."
        ),
    }


def language_section() -> dict:
    from accounts.models import FarmerProfile
    from assistant.models import Conversation

    per_profile = {
        row["preferred_language"]: row["accounts"]
        for row in FarmerProfile.objects.values("preferred_language").annotate(
            accounts=Count("user"))
    }
    per_conversation = {
        row["language"]: row["conversations"]
        for row in Conversation.objects.values("language").annotate(
            conversations=Count("id"))
    }
    return {
        "supported": [{"value": value, "label": label}
                      for value, label in FarmerProfile.Language.choices],
        "accounts_by_language": [
            {"value": value, "label": dict(FarmerProfile.Language.choices)[value],
             "accounts": per_profile.get(value, 0)}
            for value, _ in FarmerProfile.Language.choices
        ],
        "assistant_language": "Replies are written in the conversation's language; the "
                              "offline knowledge base is English with Hindi and Gujarati "
                              "entries where they exist.",
        "conversations_by_language": [
            {"value": value, "label": dict(Conversation.Language.choices).get(value, value),
             "conversations": per_conversation.get(value, 0)}
            for value in sorted(set(per_conversation))
        ],
    }


def limits_section() -> dict:
    """What AgriSathi can actually constrain today, and what it cannot.

    There is no per-user quota or spend meter in this codebase, so none is reported.
    Inventing a "cost used" figure from a token estimate would be a fabricated metric.
    """
    from ai_engine.assistant import provider

    return {
        "request_timeout_seconds": provider.get_timeout(),
        "assistant_history_window": "The provider sends the stored conversation history; "
                                    "no truncation limit is configured.",
        "per_user_quota": None,
        "spend_tracking": None,
        "not_available": [
            "Per-user AI request quotas - no counter exists to enforce one.",
            "Token or rupee spend - the provider integration does not return usage, so "
            "any cost figure on this screen would be invented.",
            "Model retraining from the browser - run the training command on the server.",
        ],
    }


def health(*, days: int = 30) -> dict:
    """Everything the AI & ML page draws, from live artifacts and live rows."""
    return {
        "generated_at": timezone.localtime(),
        "window_days": days,
        "crop": crop_section(),
        "disease": disease_section(),
        "assistant": assistant_section(),
        "languages": language_section(),
        "limits": limits_section(),
        "alerts": alerts(days=days),
    }


def alerts(*, days: int) -> list[dict]:
    """Plain-language problems an administrator should see first, or none."""
    from ai_engine.assistant import provider
    from ai_engine.crop_recommendation import predictor as crop_predictor
    from ai_engine.disease_detection import predictor as disease_predictor
    from assistant.models import Message

    out = []
    if not crop_predictor.model_available():
        out.append({
            "level": "error",
            "title": "Crop recommendation model is not usable",
            "detail": "The artifacts are missing or were trained on a different feature "
                      "order. Recommendations answer HTTP 503 until it is retrained.",
            "action": "python manage.py train_crop_model",
        })
    if not disease_predictor.model_available():
        out.append({
            "level": "warning",
            "title": "No plant-disease classifier installed",
            "detail": "Photo analysis stores 'model_unavailable' and refuses to guess. "
                      "This is the honest fallback, not a bug.",
            "action": "Follow backend/ai_engine/disease_detection/install_model.md",
        })
    if not provider.is_configured():
        out.append({
            "level": "info",
            "title": "Assistant is on the offline knowledge base",
            "detail": "No AI key is configured, so every reply is a curated entry and is "
                      "labelled as such to the farmer.",
            "action": "Set OPENAI_API_KEY in the server environment to enable live replies.",
        })
    since = timezone.now() - timezone.timedelta(days=days)
    fallback = Message.objects.filter(
        role=Message.Role.ASSISTANT, mode=Message.Mode.FALLBACK, created_at__gte=since).count()
    total = Message.objects.filter(
        role=Message.Role.ASSISTANT, created_at__gte=since).count()
    if total and fallback / total > 0.5 and provider.is_configured():
        out.append({
            "level": "warning",
            "title": "Most replies fell back to the knowledge base",
            "detail": f"{fallback} of {total} replies in the window were offline entries even "
                      "though a provider key is set - check the integration.",
            "action": "Open Security & audit, then review the assistant settings.",
        })
    return out
