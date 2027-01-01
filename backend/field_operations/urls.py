from rest_framework.routers import DefaultRouter

from field_operations.views import (CropObservationViewSet, FieldVisitViewSet,
                                    FollowUpViewSet)

router = DefaultRouter()
router.register(r"field/visits", FieldVisitViewSet, basename="fieldvisit")
router.register(r"field/observations", CropObservationViewSet, basename="cropobservation")
router.register(r"field/follow-ups", FollowUpViewSet, basename="followup")

urlpatterns = router.urls
