from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from notifications.models import Notification
from notifications.serializers import NotificationSerializer

_TRUTHY = {"1", "true", "yes", "on", "t", "y"}


def _is_truthy(value):
    """Interpret common query-string booleans; anything absent/other is False."""
    return value is not None and str(value).strip().lower() in _TRUTHY


class NotificationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """In-app notifications scoped strictly to the authenticated user.

    The queryset is always filtered by request.user, so any lookup by another
    user's id resolves to 404 (never 403), satisfying ownership isolation.
    """

    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Notification.objects.filter(user=self.request.user).select_related("user")
        # Filters only narrow the list view; detail lookups and bulk actions
        # must still see all of the user's rows so toggles/deletes don't 404.
        if getattr(self, "action", None) == "list":
            params = self.request.query_params
            if _is_truthy(params.get("unread_only")):
                qs = qs.filter(is_read=False)
            category = params.get("category")
            if category:
                qs = qs.filter(category=category)
        return qs

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        return Response({"count": self.get_queryset().filter(is_read=False).count()})

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        obj = self.get_object()
        if not obj.is_read:
            obj.is_read = True
            obj.read_at = timezone.now()
            obj.save(update_fields=["is_read", "read_at", "updated_at"])
        return Response(self.get_serializer(obj).data)

    @action(detail=True, methods=["post"])
    def unread(self, request, pk=None):
        obj = self.get_object()
        if obj.is_read or obj.read_at is not None:
            obj.is_read = False
            obj.read_at = None
            obj.save(update_fields=["is_read", "read_at", "updated_at"])
        return Response(self.get_serializer(obj).data)

    @action(detail=False, methods=["post"], url_path="mark-all-read")
    def mark_all_read(self, request):
        updated = (
            self.get_queryset()
            .filter(is_read=False)
            .update(is_read=True, read_at=timezone.now())
        )
        return Response({"updated": updated})

    @action(detail=False, methods=["post"], url_path="clear-read")
    def clear_read(self, request):
        deleted, _ = self.get_queryset().filter(is_read=True).delete()
        return Response({"deleted": deleted})
