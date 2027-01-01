"""AgriSathi URL configuration - all feature APIs versioned under /api/v1/."""
import os

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from core.views import service_root

api_v1 = [
    path("", service_root, name="api-root"),
    path("schema/", SpectacularAPIView.as_view(), name="openapi-schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="api-v1:openapi-schema"),
         name="openapi-docs"),
    path("auth/", include("accounts.urls")),
    path("", include("core.urls")),
    path("", include("dashboards.urls")),
    path("", include("farms.urls")),
    path("", include("crops.urls")),
    path("", include("recommendations.urls")),
    path("", include("assistant.urls")),
    path("", include("disease_detection.urls")),
    path("", include("weather.urls")),
    path("", include("soil.urls")),
    path("", include("irrigation.urls")),
    path("", include("calendar_tasks.urls")),
    path("", include("market_prices.urls")),
    path("", include("marketplace.urls")),
    path("", include("orders.urls")),
    path("", include("equipment.urls")),
    path("", include("farm_finance.urls")),
    path("", include("analytics.urls")),
    path("", include("schemes.urls")),
    path("", include("learning.urls")),
    path("", include("community.urls")),
    path("", include("consultations.urls")),
    path("", include("notifications.urls")),
    path("", include("reports.urls")),
    path("", include("logistics.urls")),
    path("", include("warehouse.urls")),
    path("", include("cooperatives.urls")),
    path("", include("field_operations.urls")),
    path("", include("support.urls")),
    path("", include("insurance.urls")),
    path("", include("traceability.urls")),
    path("", include("planning.urls")),
    path("", include("copilot.urls")),
    path("", include("action_planner.urls")),
    path("", include("farm_twin.urls")),
    path("", include("offline.urls")),
    path("", include("audit.urls")),
    path("", include("adminpanel.urls")),
    path("", include("farmer_requests.urls")),
]

urlpatterns = [
    path("", service_root, name="service-root"),
    path("django/admin/", admin.site.urls),
    path("api/v1/", include((api_v1, "api-v1"))),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
elif os.getenv("SERVE_MEDIA", "false").strip().lower() in ("1", "true", "yes"):
    urlpatterns += [
        re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
    ]

admin.site.site_header = "AgriSathi Administration"
