"""AgriSathi Django settings."""
import os
from datetime import timedelta
import importlib.util
from pathlib import Path

from django.core.management.utils import get_random_secret_key
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY_FILE = BASE_DIR / ".secret_key"
_PLACEHOLDER_KEYS = {
    "",
    "change-me-to-a-long-random-string",
    "django-insecure-dev-only-key-change-me-in-production",
}


def _resolve_secret_key():
    """Use DJANGO_SECRET_KEY, else keep one stable-but-private key per install.

    A single shared dev default would let a token minted by one checkout of this
    project authenticate against another, which is confusing and unsafe.
    """
    value = os.getenv("DJANGO_SECRET_KEY", "").strip()
    if value not in _PLACEHOLDER_KEYS:
        return value
    if SECRET_KEY_FILE.exists():
        stored = SECRET_KEY_FILE.read_text(encoding="utf-8").strip()
        if stored:
            return stored
    generated = get_random_secret_key()
    SECRET_KEY_FILE.write_text(generated, encoding="utf-8")
    return generated


SECRET_KEY = _resolve_secret_key()
DEBUG = os.getenv("DJANGO_DEBUG", "true").strip().lower() in ("1", "true", "yes")
ALLOWED_HOSTS = [
    h.strip()
    for h in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if h.strip()
]
if DEBUG and "*" not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append("localhost")
    ALLOWED_HOSTS.append("127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # third party
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "drf_spectacular",
    # local
    "core",
    "accounts",
    "dashboards",
    "farms",
    "crops",
    "recommendations",
    "assistant",
    "disease_detection",
    "weather",
    "soil",
    "irrigation",
    "calendar_tasks",
    "market_prices",
    "marketplace",
    "orders",
    "equipment",
    "farm_finance",
    "analytics",
    "schemes",
    "learning",
    "community",
    "consultations",
    "notifications",
    "reports",
    "logistics",
    "warehouse",
    "cooperatives",
    "field_operations",
    "support",
    # wave 3 - farm records that connect the existing modules
    "insurance",
    "traceability",
    "planning",
    "copilot",
    "action_planner",
    "farm_twin",
    "offline",
    "audit",
    "adminpanel",
    "farmer_requests",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    *(
        ["whitenoise.middleware.WhiteNoiseMiddleware"]
        if importlib.util.find_spec("whitenoise") is not None
        else []
    ),
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

FRONTEND_URLS = [
    u.strip()
    for u in os.getenv("FRONTEND_URL", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if u.strip()
]

CORS_ALLOWED_ORIGINS = FRONTEND_URLS
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = [
    u.strip()
    for u in os.getenv("DJANGO_CSRF_TRUSTED_ORIGINS", os.getenv("FRONTEND_URL", "")).split(",")
    if u.strip() and (u.strip().startswith("http://") or u.strip().startswith("https://"))
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

def _database_from_url(url: str) -> dict:
    """Turn a postgresql:// (or postgres://) URL into Django database settings."""
    from urllib.parse import unquote, urlparse

    parsed = urlparse(url)
    if parsed.scheme not in ("postgres", "postgresql"):
        raise ValueError(
            f"DATABASE_URL scheme {parsed.scheme!r} is not supported; "
            "use postgresql:// or leave DATABASE_URL empty for SQLite.")
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(parsed.path).lstrip("/"),
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname or "",
        "PORT": str(parsed.port or ""),
        "CONN_MAX_AGE": int(os.getenv("DB_CONN_MAX_AGE", "60")),
    }


def _database_config() -> dict:
    """SQLite for development; DATABASE_URL switches the same schema to PostgreSQL.

    Migrations are engine-agnostic, so a multi-user pilot move to PostgreSQL is a
    configuration change plus a data load - not a schema rewrite.
    """
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        return _database_from_url(url)
    # DJANGO_SQLITE_PATH points a run at a separate file - used by demos and by
    # parallel checks so neither one writes into the developer's working database.
    sqlite_path = os.getenv("DJANGO_SQLITE_PATH", "").strip()
    return {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": Path(sqlite_path) if sqlite_path else BASE_DIR / "db.sqlite3",
        "OPTIONS": {"timeout": 20},
        # DJANGO_TEST_DB_NAME lets concurrent test runs each own one SQLite file;
        # unset, Django keeps its own default throwaway test database name.
        "TEST": {"NAME": os.getenv("DJANGO_TEST_DB_NAME") or None},
    }


DATABASES = {"default": _database_config()}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_PAGINATION_CLASS": "core.pagination.StandardResultsPagination",
    "PAGE_SIZE": 25,
    "EXCEPTION_HANDLER": "core.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {"anon": "60/min", "user": "300/min", "chat": "20/min", "auth": "30/min"},
    "DEFAULT_SCHEMA_CLASS": "core.schema.AgriSathiAutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "AgriSathi API",
    "DESCRIPTION": (
        "Versioned REST API for the AgriSathi agriculture service platform. "
        "Every endpoint is served by Django and enforces authentication, ownership "
        "and role permissions on the server; the React frontend is never the "
        "access-control layer. Device telemetry authenticates with a per-device "
        "key header instead of a user session."
    ),
    "VERSION": "1.0.0",
    # drf-spectacular's own deploy check replays every schema warning into
    # `manage.py check --deploy`, which buries the security.W* findings a reviewer is
    # there to read. Schema quality is checked by running
    # `manage.py spectacular --file openapi.yaml` and reading its "Errors: 0" trailer -
    # not with --fail-on-warn, which fails on the 481 cosmetic enum-name warnings.
    "ENABLE_DJANGO_DEPLOY_CHECK": False,
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": "/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
    "SORT_OPERATIONS": False,
    "TAGS": [
        {"name": "auth", "description": "Registration, login, refresh, password reset, profile."},
        {"name": "farm", "description": "Farms, crops, soil, weather, irrigation and tasks."},
        {"name": "ai", "description": "Crop recommendation, disease detection, assistant."},
        {"name": "market", "description": "Produce listings, orders, equipment, bookings."},
        {"name": "iot", "description": "Device registration, key rotation, telemetry ingest."},
        {"name": "admin", "description": "Platform statistics, verification, moderation, audit."},
    ],
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=int(os.getenv("JWT_ACCESS_MINUTES", "120"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=int(os.getenv("JWT_REFRESH_DAYS", "7"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": False,
}

# ---- email (password reset) ----
# Console by default: the reset link prints in the runserver window, so local setup
# needs no SMTP account. Set EMAIL_BACKEND to the SMTP backend and the four EMAIL_*
# variables below for a real deployment.
EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend").strip()
EMAIL_HOST = os.getenv("EMAIL_HOST", "").strip()
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "").strip()
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "").strip()
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "true").strip().lower() in ("1", "true", "yes")
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "AgriSathi <no-reply@agrisathi.local>")
#: Reset links expire after one hour by default (Django's own default is three days).
PASSWORD_RESET_TIMEOUT = int(os.getenv("PASSWORD_RESET_TIMEOUT", "3600"))

# ---- AI / external integrations (all optional; features degrade honestly) ----
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip()
AI_REQUEST_TIMEOUT = int(os.getenv("AI_REQUEST_TIMEOUT", "30"))

WEATHER_API_KEY = os.getenv("WEATHER_API_KEY", "").strip()
WEATHER_PROVIDER = os.getenv("WEATHER_PROVIDER", "open-meteo").strip().lower()
MARKET_DATA_API_KEY = os.getenv("MARKET_DATA_API_KEY", "").strip()

#: Public origin a QR code should point at. Falls back to the local frontend origin so a
#: scanned code resolves to the verification page instead of the API host.
TRACE_PUBLIC_BASE_URL = os.getenv("TRACE_PUBLIC_BASE_URL", "").strip().rstrip("/") or [
    u.strip()
    for u in os.getenv("FRONTEND_URL", "http://localhost:5173").split(",")
    if u.strip()
][0]

# ML artifact locations (project-relative, never cwd-dependent)
AI_ENGINE_DIR = BASE_DIR / "ai_engine"
CROP_MODEL_DIR = AI_ENGINE_DIR / "crop_recommendation" / "artifacts"
DISEASE_MODEL_DIR = AI_ENGINE_DIR / "disease_detection" / "artifacts"

LOGOUT_ON_GET = True

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    # A government-facing deployment serves farmers' records over the public internet, so
    # transport and cookie hardening switch on with production rather than per-install.
    SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "true").strip().lower() in ("1", "true", "yes")
    SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "31536000"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = False
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    CSRF_COOKIE_SAMESITE = "Lax"

DEFAULT_SEED_CURRENCY = "INR"
