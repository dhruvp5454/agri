from django.urls import path

from core.views import IntegrationStatusView

urlpatterns = [
    path("system/integrations/", IntegrationStatusView.as_view(), name="integration-status"),
]
