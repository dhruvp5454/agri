from rest_framework.routers import DefaultRouter

from marketplace.views import InquiryViewSet, ProduceListingViewSet, ReviewViewSet

router = DefaultRouter()
router.register(r"marketplace/listings", ProduceListingViewSet, basename="producelisting")
router.register(r"marketplace/inquiries", InquiryViewSet, basename="listinginquiry")
router.register(r"marketplace/reviews", ReviewViewSet, basename="listingreview")

urlpatterns = router.urls
