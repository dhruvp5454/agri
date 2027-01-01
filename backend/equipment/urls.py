from rest_framework.routers import DefaultRouter

from equipment.views import (
    BookingViewSet,
    EquipmentReviewViewSet,
    EquipmentViewSet,
    MaintenanceRecordViewSet,
)

router = DefaultRouter()
router.register(r"equipment/bookings", BookingViewSet, basename="booking")
router.register(r"maintenance-records", MaintenanceRecordViewSet, basename="maintenancerecord")
router.register(r"equipment-reviews", EquipmentReviewViewSet, basename="equipmentreview")
router.register(r"equipment", EquipmentViewSet, basename="equipment")

urlpatterns = router.urls
