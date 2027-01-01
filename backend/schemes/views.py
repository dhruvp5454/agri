from django.db.models import Q
from rest_framework import viewsets
from rest_framework.permissions import BasePermission, SAFE_METHODS

from schemes.models import Scheme
from schemes.serializers import SchemeSerializer

_TRUTHY = {"1", "true", "yes", "on"}


class PublicReadOrStaffWrite(BasePermission):
    """Anyone may browse schemes; only Django staff may create or change them."""

    message = "Government scheme records can only be created or edited by staff."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class SchemeViewSet(viewsets.ModelViewSet):
    """Public catalogue of verified government schemes (staff-managed content)."""

    serializer_class = SchemeSerializer
    permission_classes = [PublicReadOrStaffWrite]

    def get_queryset(self):
        params = self.request.query_params
        is_staff = bool(self.request.user and self.request.user.is_authenticated and self.request.user.is_staff)

        queryset = Scheme.objects.all()
        if is_staff:
            # Staff audit retired records: hidden from the list unless asked for,
            # but always reachable by direct lookup.
            if self.action == "list" and params.get("include_inactive", "").lower() not in _TRUTHY:
                queryset = queryset.filter(is_active=True)
        else:
            queryset = queryset.filter(is_active=True)

        categories = [c for c in params.get("category", "").split(",") if c.strip()]
        if categories:
            queryset = queryset.filter(category__in=categories)

        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(short_code__icontains=search)
                | Q(description__icontains=search)
            )

        state = params.get("state", "").strip()
        if state:
            # All-India schemes match every state; scoped schemes must list the state.
            queryset = queryset.filter(
                Q(state_scope__iexact="all")
                | Q(state_scope="")
                | Q(state_scope__icontains=state)
            )

        active = params.get("is_active", "").strip().lower()
        if is_staff and active in ("true", "false", "1", "0"):
            queryset = queryset.filter(is_active=active in ("true", "1"))

        ordering = params.get("ordering", "name").strip()
        allowed = {"name", "-name", "created_at", "-created_at", "source_verified_on", "-source_verified_on"}
        if ordering in allowed:
            queryset = queryset.order_by(ordering)
        else:
            queryset = queryset.order_by("name")
        return queryset
