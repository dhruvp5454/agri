from rest_framework.routers import DefaultRouter

from logistics.views import TransportRequestViewSet, VehicleViewSet

router = DefaultRouter()
router.register(r"transport/vehicles", VehicleViewSet, basename="vehicle")
router.register(r"transport/requests", TransportRequestViewSet, basename="transport-request")

urlpatterns = router.urls
