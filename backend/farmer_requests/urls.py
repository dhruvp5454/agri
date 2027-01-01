from django.urls import path
from rest_framework.routers import DefaultRouter

from farmer_requests.views import (
    ContactInquiryViewSet,
    CropReliefClaimViewSet,
    InfrastructureRequestViewSet,
    PublicFarmerAssistantView,
    SubsidyApplicationViewSet,
)

router = DefaultRouter()
router.register(r"intake/subsidies", SubsidyApplicationViewSet, basename="intake-subsidy")
router.register(r"intake/crop-relief", CropReliefClaimViewSet, basename="intake-crop-relief")
router.register(r"intake/infrastructure", InfrastructureRequestViewSet, basename="intake-infrastructure")
router.register(r"intake/contact", ContactInquiryViewSet, basename="intake-contact")

urlpatterns = [
    path("intake/assistant/", PublicFarmerAssistantView.as_view(), name="intake-assistant"),
    *router.urls,
]
