from rest_framework.routers import DefaultRouter

from farm_finance.views import TransactionViewSet

router = DefaultRouter()
router.register("finance/transactions", TransactionViewSet, basename="transaction")

urlpatterns = router.urls
