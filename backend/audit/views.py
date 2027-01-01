"""Admin-only read surface over the platform's activity trails.

Two sources, deliberately kept apart because they answer different questions:

* `audit/events/`     - AgriSathi's own trail of identity and privilege actions, and
* `audit/admin-log/`  - Django's built-in log of changes made in `/django/admin/`.

Both require the Admin workspace on the server. Nothing here is derivable from a URL guess:
a farmer asking for `audit/events/` gets HTTP 403, not an empty list.
"""
from __future__ import annotations

from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Role
from accounts.models import Role
from audit.models import AuditEvent
from audit.serializers import AuditEventSerializer
from audit.services import admin_log, events_queryset, summary
from core.pagination import StandardResultsPagination
from core.permissions import IsAdminRole


class AuditEventView(ListAPIView):
    """The trail, newest first, filtered server-side. Admin workspace only."""

    serializer_class = AuditEventSerializer
    permission_classes = [IsAdminRole]
    pagination_class = StandardResultsPagination

    def get_queryset(self):
        p = self.request.query_params
        return events_queryset(
            action=p.get("action", "").strip(),
            actor_id=p.get("actor", "").strip(),
            target_id=p.get("target", "").strip(),
            workspace=p.get("workspace", "").strip(),
            via=p.get("via", "").strip(),
            days=p.get("days", "").strip() or None,
            search=p.get("search", "").strip(),
        )


class AuditSummaryView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        days = request.query_params.get("days", "30")
        try:
            days = max(1, min(int(days), 365))
        except (TypeError, ValueError):
            days = 30
        return Response({"success": True, **summary(days)})


class AuditActionView(APIView):
    """The action codes, sources and workspaces that exist, so the filter UI is never a
    hardcoded list in React."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        return Response(
            {
                "success": True,
                "actions": [{"value": v, "label": l} for v, l in AuditEvent.Action.choices],
                "via": [{"value": v, "label": l} for v, l in AuditEvent.Via.choices],
                "workspaces": [{"value": r.value, "label": r.label} for r in Role],
            }
        )


class AuditAdminLogView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        try:
            limit = max(1, min(int(request.query_params.get("limit", "100")), 300))
        except (TypeError, ValueError):
            limit = 100
        rows = admin_log(limit=limit, search=request.query_params.get("search", "").strip())
        return Response({"success": True, "count": len(rows), "results": rows})
