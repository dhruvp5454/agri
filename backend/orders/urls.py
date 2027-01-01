from rest_framework.routers import DefaultRouter

from orders.views import DeliveryAddressViewSet, OrderViewSet

router = DefaultRouter()
router.register(r"orders", OrderViewSet, basename="order")
router.register(r"delivery-addresses", DeliveryAddressViewSet, basename="deliveryaddress")

urlpatterns = router.urls
