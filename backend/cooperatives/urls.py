from rest_framework.routers import DefaultRouter

from cooperatives.views import (BulkPurchaseViewSet, BulkSaleListingViewSet,
                                CooperativeViewSet, MembershipViewSet)

router = DefaultRouter()
router.register(r"cooperative/societies", CooperativeViewSet, basename="cooperative")
router.register(r"cooperative/memberships", MembershipViewSet, basename="cooperative-member")
router.register(r"cooperative/bulk-purchases", BulkPurchaseViewSet, basename="bulk-purchase")
router.register(r"cooperative/bulk-sales", BulkSaleListingViewSet, basename="bulk-sale")

urlpatterns = router.urls
