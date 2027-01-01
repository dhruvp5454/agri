from rest_framework.routers import DefaultRouter

from support.views import TicketViewSet

router = DefaultRouter()
router.register(r"support/tickets", TicketViewSet, basename="ticket")

# `/support/tickets/{id}/messages/` is the `messages` detail action on the same viewset,
# so the nested thread needs no second route of its own.
urlpatterns = router.urls
