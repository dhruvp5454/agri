"""Dashboard and platform-overview endpoints for the role workspaces."""
from django.contrib.auth.models import User
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Role
from core.exceptions import api_error_response
from core.permissions import IsAdminRole
from dashboards.services import build_dashboard


class DashboardView(APIView):
    """GET /api/v1/dashboard/ - aggregates for one workspace this account holds.

    `?role=` is checked against the caller's approved grants inside `build_dashboard`,
    so asking for `?role=admin` without that workspace is a 403 rather than a data leak.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        role = (request.query_params.get("role") or "").strip() or None
        if role and role not in Role.values:
            return api_error_response(
                "unknown_workspace", f"'{role}' is not a workspace AgriSathi offers."
            )
        try:
            payload = build_dashboard(request.user, role)
        except ValueError as exc:
            return api_error_response("workspace_not_granted", str(exc), status_code=403)
        return Response({"success": True, **payload})


class PlatformOverviewView(APIView):
    """GET /api/v1/platform/overview/ - admin-only platform-wide numbers."""

    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        try:
            payload = build_dashboard(request.user, Role.ADMIN)
        except ValueError as exc:
            return api_error_response("workspace_not_granted", str(exc), status_code=403)
        return Response(
            {
                "success": True,
                "role": payload["role"],
                "generated_at": payload["generated_at"],
                "total_users": User.objects.count(),
                "metrics": payload["metrics"],
                "focus": payload["focus"],
            }
        )
