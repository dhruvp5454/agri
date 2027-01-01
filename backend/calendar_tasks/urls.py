from rest_framework.routers import DefaultRouter

from calendar_tasks.views import FarmTaskViewSet

router = DefaultRouter()
router.register("tasks", FarmTaskViewSet, basename="farmtask")

urlpatterns = router.urls
