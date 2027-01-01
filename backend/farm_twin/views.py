"""Smart Farm Digital Twin API.

Read-only, Farmer-workspace only, and scoped to the caller's own rows before anything is drawn.
A farm or crop id that belongs to somebody else answers 404 - the twin never confirms that the
record exists elsewhere. Nothing here writes: opening a tile calls `action_planner.plan()`, which
reads the stored plan instead of regenerating it.

* `GET /api/v1/twin/`                 every farm this account owns, with plot counts
* `GET /api/v1/twin/farm/?farm=<id>`  the twin for one farm (tiles, weather, soil, tasks, history)
* `GET /api/v1/twin/plot/?farm=&crop=` one tile opened: its records plus its planner actions
"""
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Role
from accounts.services import has_role
from action_planner import services as planner
from action_planner.serializers import FarmActionSerializer
from core.exceptions import api_error_response
from farm_twin import services


def farmer_gate(request):
    """403 `workspace_not_granted` when the account has no Farmer grant, else None."""
    if not has_role(request.user, Role.FARMER):
        return api_error_response(
            "workspace_not_granted",
            f"The {Role(Role.FARMER).label} workspace is required for the farm twin.",
            status_code=403,
        )
    return None


def _args(request, farm_required=False):
    """Resolve ?farm= and ?crop= against this user's rows. Returns (farm, crop, error)."""
    farm, error = planner.resolve_farm(request.user, request.query_params.get("farm"))
    if error:
        return None, None, api_error_response(error[0], error[1], status_code=404)
    if farm_required and farm is None:
        return None, None, api_error_response(
            "farm_required",
            "Pass ?farm=<id> - the twin draws one farm at a time. GET /api/v1/twin/ lists yours.",
            status_code=400)
    crop = None
    if farm is not None:
        crop, error = planner.resolve_crop(request.user, request.query_params.get("crop"), farm)
        if error:
            return None, None, api_error_response(error[0], error[1], status_code=404)
    return farm, crop, None


class FarmIndexView(APIView):
    """`GET /api/v1/twin/` - the farm switcher: owned farms with the numbers the map needs."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        return Response({"success": True, **services.farm_index(request.user)})


class FarmTwinView(APIView):
    """`GET /api/v1/twin/farm/` - the whole derived twin for one farm."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        farm, _crop, error = _args(request)
        if error:
            return error
        return Response({"success": True, **services.farm_twin(request.user, farm=farm)})


class PlotDetailView(APIView):
    """`GET /api/v1/twin/plot/` - one tile opened, with its records and its suggested actions."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        farm, crop, error = _args(request, farm_required=True)
        if error:
            return error
        if crop is None:
            return api_error_response(
                "crop_required",
                "Pass ?crop=<id> for the plot you tapped; a tile is one crop record.",
                status_code=400)
        payload = services.plot_detail(request.user, farm, crop)
        payload["actions"] = FarmActionSerializer(
            payload["actions"], many=True, context={"request": request}).data
        return Response(payload)
