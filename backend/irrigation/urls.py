from django.urls import path
from rest_framework.routers import DefaultRouter

from irrigation.views import (
    DeviceTelemetryView,
    DeviceViewSet,
    IrrigationRecommendationView,
    IrrigationScheduleViewSet,
    SensorReadingViewSet,
)

router = DefaultRouter()
router.register("irrigation/schedules", IrrigationScheduleViewSet, basename="irrigationschedule")
router.register("irrigation/devices", DeviceViewSet, basename="irrigationdevice")
router.register("irrigation/readings", SensorReadingViewSet, basename="sensorreading")

urlpatterns = [
    path("irrigation/recommendations/", IrrigationRecommendationView.as_view(),
         name="irrigation-recommendations"),
    path("irrigation/telemetry/", DeviceTelemetryView.as_view(),
         name="irrigation-telemetry"),
] + router.urls
