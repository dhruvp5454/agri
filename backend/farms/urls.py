from rest_framework.routers import DefaultRouter

from farms.views import FarmViewSet

router = DefaultRouter()
router.register("farms", FarmViewSet, basename="farm")

urlpatterns = router.urls
