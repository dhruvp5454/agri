from django.urls import path
from rest_framework.routers import DefaultRouter

from consultations.views import (
    ConsultationRequestViewSet,
    ExpertAvailabilityViewSet,
    ExpertDirectoryViewSet,
    ExpertProfileView,
)

router = DefaultRouter()
router.register("consultations", ConsultationRequestViewSet, basename="consultation")
router.register("experts", ExpertDirectoryViewSet, basename="expert-directory")
router.register("expert-availability", ExpertAvailabilityViewSet, basename="expert-availability")

urlpatterns = [
    path("expert-profile/", ExpertProfileView.as_view(), name="expert-profile"),
] + router.urls
