from django.urls import path

from dashboards.views import DashboardView, PlatformOverviewView

urlpatterns = [
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
    path("platform/overview/", PlatformOverviewView.as_view(), name="platform-overview"),
]
