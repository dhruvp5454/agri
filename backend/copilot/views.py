"""Copilot API - the only writes are saved snapshots the farmer explicitly asks for.

Every endpoint is gated on the Farmer workspace and enforced here, not in React: an
account without that grant gets 403 with `workspace_not_granted`. A `?farm=` id the caller
does not own is 404 (never 403) so the existence of another farmer's farm is not leaked.

* `GET  /api/v1/copilot/brief/?farm=&date=`    live, prioritised brief - reads only, never writes
* `POST /api/v1/copilot/briefs/`               save today's brief as a snapshot
* `GET  /api/v1/copilot/briefs/`               this farmer's saved snapshots, newest first
* `DELETE /api/v1/copilot/briefs/{id}/`        delete one of the caller's own snapshots
* `GET  /api/v1/copilot/checklist/?farm=`      real due tasks + today's irrigation + high alerts
* `GET  /api/v1/copilot/sources/`              the sources the copilot may read, with row counts
"""
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Role
from accounts.services import has_role
from copilot import services
from copilot.models import CopilotBrief
from copilot.serializers import CopilotBriefSerializer
from core.exceptions import api_error_response
from core.pagination import StandardResultsPagination


def farmer_gate(request):
    """Return an error Response when the caller lacks the Farmer workspace, else None.

    The copilot summarises a farmer's own fields, ledger and follow-ups, so it belongs to
    the Farmer workspace. Note that this checks the *grant*, not the active role: `seed_roles`
    gives every demo account the Farmer grant alongside its own workspace, so an administrator
    who holds it passes this gate - and then sees a brief built only from their own (usually
    empty) rows. An account whose Farmer grant was revoked is refused with the same envelope
    the rest of AgriSathi uses.
    """
    if not has_role(request.user, Role.FARMER):
        return api_error_response(
            "workspace_not_granted",
            f"The {Role(Role.FARMER).label} workspace is required for the farm copilot.",
            status_code=403,
        )
    return None


def _preferred_language(user):
    profile = getattr(user, "profile", None)
    language = getattr(profile, "preferred_language", None)
    return language if language in ("en", "hi", "gu", "mr") else "en"


def _farm_arg(request):
    """Resolve `?farm=` / body `farm`. Returns (farm, error_response)."""
    raw = request.query_params.get("farm") or (
        request.data.get("farm") if hasattr(request.data, "get") else None)
    try:
        farm, error = services.resolve_farm(request.user, raw)
    except Exception:  # pragma: no cover - resolve_farm only returns a tuple
        return None, api_error_response(
            "not_found", "No farm with that id belongs to you.", status_code=404)
    if error:
        return None, api_error_response(error[0], error[1], status_code=404)
    return farm, None


def _date_arg(request):
    """Resolve `?date=` / body `date`. Returns (date_or_None, error_response)."""
    raw = request.query_params.get("date") or (
        request.data.get("date") if hasattr(request.data, "get") else None)
    if not raw:
        return None, None
    parsed = services._parse_date(raw)
    if parsed is None:
        return None, api_error_response(
            "invalid_date", "Date must be in YYYY-MM-DD format.", status_code=400)
    return parsed, None


class BriefView(APIView):
    """`GET /api/v1/copilot/brief/` - the live, prioritised daily brief. No writes."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        farm, error = _farm_arg(request)
        if error:
            return error
        date, error = _date_arg(request)
        if error:
            return error
        brief = services.build_brief(request.user, farm=farm, date=date, language=_preferred_language(request.user))
        return Response({"success": True, **brief})


class ChecklistView(APIView):
    """`GET /api/v1/copilot/checklist/` - what genuinely needs doing right now."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        farm, error = _farm_arg(request)
        if error:
            return error
        date, error = _date_arg(request)
        if error:
            return error
        checklist = services.build_checklist(request.user, farm=farm, date=date)
        return Response({"success": True, **checklist})


class SourcesView(APIView):
    """`GET /api/v1/copilot/sources/` - the transparency panel: allowed sources + row counts."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        farm, error = _farm_arg(request)
        if error:
            return error
        rows = services._source_transparency(request.user, farm)
        return Response({
            "success": True,
            "farm": farm.pk if farm else None,
            "generated_at": timezone.localtime(),
            "read_scope": "Only this farmer's own rows are ever read.",
            "never_reads": ["community", "private consultations", "other users' rows",
                            "raw assistant transcripts"],
            "sources": rows,
        })


class BriefsView(APIView):
    """`GET/POST /api/v1/copilot/briefs/` - saved snapshots: list the caller's own, or save one."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        queryset = (CopilotBrief.objects.filter(farmer=request.user)
                    .select_related("farm", "farmer").order_by("-generated_at", "-id"))
        paginator = StandardResultsPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = CopilotBriefSerializer(page, many=True, context={"request": request})
        if page is not None:
            return paginator.get_paginated_response(serializer.data)
        return Response(serializer.data)

    def post(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        farm, error = _farm_arg(request)
        if error:
            return error
        date, error = _date_arg(request)
        if error:
            return error
        brief = services.save_brief(request.user, farm=farm, date=date,
                                    language=_preferred_language(request.user))
        return Response(CopilotBriefSerializer(brief, context={"request": request}).data,
                        status=201)


class BriefDetailView(APIView):
    """`DELETE /api/v1/copilot/briefs/{id}/` - remove one of the caller's own snapshots (404 otherwise)."""

    permission_classes = [IsAuthenticated]

    def _get(self, request, pk):
        denied = farmer_gate(request)
        if denied:
            return None, denied
        brief = CopilotBrief.objects.filter(pk=pk, farmer=request.user).first()
        if brief is None:
            return None, api_error_response(
                "not_found", "No saved brief with that id belongs to you.", status_code=404)
        return brief, None

    def get(self, request, pk):
        brief, error = self._get(request, pk)
        if error:
            return error
        return Response(CopilotBriefSerializer(brief, context={"request": request}).data)

    def delete(self, request, pk):
        brief, error = self._get(request, pk)
        if error:
            return error
        brief.delete()
        return Response(status=204)
