from rest_framework.routers import DefaultRouter

from soil.views import SoilTestViewSet

router = DefaultRouter()
router.register("soil-tests", SoilTestViewSet, basename="soiltest")

urlpatterns = router.urls
