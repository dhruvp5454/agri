from rest_framework.routers import DefaultRouter

from market_prices.views import MarketPriceViewSet

router = DefaultRouter()
router.register(r"market-prices", MarketPriceViewSet, basename="marketprice")

urlpatterns = router.urls
