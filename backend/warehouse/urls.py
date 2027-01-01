from rest_framework.routers import DefaultRouter

from warehouse.views import StorageBookingViewSet, StorageFacilityViewSet

router = DefaultRouter()
router.register(r"storage/facilities", StorageFacilityViewSet, basename="storage-facility")
router.register(r"storage/bookings", StorageBookingViewSet, basename="storage-booking")

urlpatterns = router.urls
