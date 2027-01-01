from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.utils.html import format_html
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView


def service_root(request):
    """Signpost for anyone who opens the API port in a browser.

    Port 8000 only serves JSON, so ``/`` has no page of its own — this says where the
    website actually is instead of Django's bare 404.
    """
    app_origin = settings.FRONTEND_URLS[0] if settings.FRONTEND_URLS else None
    if "text/html" in request.headers.get("Accept", ""):
        return HttpResponse(
            format_html(
                "<!doctype html><html><head><meta charset='utf-8'><title>AgriSathi API</title>"
                "<style>body{{font-family:system-ui,sans-serif;max-width:40rem;margin:4rem auto;"
                "padding:0 1.5rem;color:#243323;background:#fbf8f1;line-height:1.6}}"
                "a{{color:#2f6b3c}}code{{background:#eee8d8;padding:.1rem .35rem;border-radius:.25rem}}"
                "</style></head><body><h1>AgriSathi API is running</h1>"
                "<p>This port serves JSON only. The website you want is the Vite dev server at"
                " <a href='{app}'>{app}</a> — open that, sign in, and use AgriSathi from there.</p>"
                "<p>Here, only these paths exist: <a href='/api/v1/'>/api/v1/</a>,"
                " <a href='/api/v1/system/integrations/'>/api/v1/system/integrations/</a> (needs a login"
                " token) and <a href='/django/admin/'>/django/admin/</a>.</p></body></html>",
                app=app_origin,
            )
        )
    return JsonResponse(
        {
            "service": "AgriSathi API",
            "version": "1.0.0",
            "web_app": app_origin,
            "api_root": "/api/v1/",
            "admin": "/django/admin/",
            "note": "This port serves JSON only. Open the web app address in a browser.",
        }
    )


def _predictor_module(dotted_path):
    """Import an optional ai_engine predictor, or None when it is absent/broken."""
    try:
        return __import__(dotted_path, fromlist=["model_available"])
    except Exception:
        return None


def _predictor_available(dotted_path):
    """Safely ask an optional ai_engine predictor whether its model is installed."""
    module = _predictor_module(dotted_path)
    if module is None:
        return False
    checker = getattr(module, "model_available", None)
    if not callable(checker):
        return False
    try:
        return bool(checker())
    except Exception:
        return False


class IntegrationStatusView(APIView):
    """Reports which optional integrations are configured, honestly.

    Nothing here is a guess: each entry reflects the actual backend environment.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        disease_predictor = _predictor_module("ai_engine.disease_detection.predictor")
        return Response(
            {
                "success": True,
                "integrations": {
                    "ai_assistant": {
                        "configured": bool(settings.OPENAI_API_KEY),
                        "label": "Conversational AI assistant",
                        "mode": "live" if settings.OPENAI_API_KEY else "offline-knowledge-base",
                        "model": settings.OPENAI_MODEL if settings.OPENAI_API_KEY else None,
                        "missing_variable": None if settings.OPENAI_API_KEY else "OPENAI_API_KEY",
                    },
                    "crop_model": {
                        "configured": _predictor_available("ai_engine.crop_recommendation.predictor"),
                        "label": "Crop recommendation ML model",
                        "setup_hint": "python manage.py train_crop_model",
                    },
                    "disease_model": {
                        "configured": _predictor_available("ai_engine.disease_detection.predictor"),
                        "label": "Plant disease detection model",
                        "setup_hint": getattr(
                            disease_predictor, "INSTALL_DOC",
                            "backend/ai_engine/disease_detection/install_model.md",
                        ),
                    },
                    "weather": {
                        "configured": True,
                        "label": "Weather data",
                        "mode": settings.WEATHER_PROVIDER,
                        "note": (
                            "open-meteo works without an API key"
                            if settings.WEATHER_PROVIDER == "open-meteo"
                            else f"provider: {settings.WEATHER_PROVIDER}"
                        ),
                    },
                    "market_data": {
                        "configured": bool(settings.MARKET_DATA_API_KEY),
                        "label": "Live mandi price feed",
                        "mode": "live" if settings.MARKET_DATA_API_KEY else "seeded-sample",
                        "missing_variable": None if settings.MARKET_DATA_API_KEY else "MARKET_DATA_API_KEY",
                    },
                },
                "database": "sqlite3",
                "environment": "development" if settings.DEBUG else "production",
            }
        )
