"""Action planner API.

Every route is gated on the Farmer workspace and enforced here, not in React. A farm, crop
or action id that does not belong to the caller answers 404 - never 403 - so the planner does
not confirm that somebody else has a record with that id.

* `GET  /api/v1/planner/plan/?farm=&crop=&status=`   the stored plan + live data gaps (no writes)
* `POST /api/v1/planner/generate/`                   rebuild the plan from the current records
* `GET  /api/v1/planner/actions/?status=&farm=&crop=`  paginated history of the caller's actions
* `GET  /api/v1/planner/actions/{id}/`               one action, fully explained
* `POST /api/v1/planner/actions/{id}/accept/`        create the real calendar task
* `POST /api/v1/planner/actions/{id}/dismiss/`       suppress this suggestion
* `POST /api/v1/planner/actions/{id}/schedule/`      park it with a date, task created on accept
* `POST /api/v1/planner/actions/{id}/reopen/`        undo a dismissal or an expiry
* `POST /api/v1/planner/actions/{id}/outcome/`       record what actually happened
* `GET  /api/v1/planner/sources/?farm=`              which tables were read, with row counts
* `GET  /api/v1/planner/outcomes/`                   acceptance and outcome report over own rows
"""
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Role
from accounts.services import has_role
from action_planner import services
from action_planner.models import FarmAction
from action_planner.serializers import FarmActionSerializer
from core.exceptions import api_error_response
from core.pagination import StandardResultsPagination


def farmer_gate(request):
    """403 `workspace_not_granted` when the account has no Farmer grant, else None."""
    if not has_role(request.user, Role.FARMER):
        return api_error_response(
            "workspace_not_granted",
            f"The {Role(Role.FARMER).label} workspace is required for the action planner.",
            status_code=403,
        )
    return None


def _body(request):
    return request.data if hasattr(request.data, "get") else {}


def _args(request):
    """Resolve farm/crop from query params or body. Returns (farm, crop, error Response)."""
    raw_farm = request.query_params.get("farm") or _body(request).get("farm")
    raw_crop = request.query_params.get("crop") or _body(request).get("crop")
    farm, error = services.resolve_farm(request.user, raw_farm)
    if error:
        return None, None, api_error_response(error[0], error[1], status_code=404)
    crop, error = services.resolve_crop(request.user, raw_crop, farm)
    if error:
        return None, None, api_error_response(error[0], error[1], status_code=404)
    return farm, crop, None


def _fail(exc):
    return api_error_response(exc.code, exc.message, status_code=exc.status_code)


class PlanView(APIView):
    """`GET /api/v1/planner/plan/` - the plan as it stands, plus the live gaps in the records."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        farm, crop, error = _args(request)
        if error:
            return error
        status_arg = request.query_params.get("status")
        plan = services.plan(request.user, farm=farm, crop=crop, status=status_arg)
        plan["actions"] = FarmActionSerializer(
            plan["actions"], many=True, context={"request": request}).data
        return Response({"success": True, **plan})


class GenerateView(APIView):
    """`POST /api/v1/planner/generate/` - re-read the records and persist the resulting plan."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        farm, crop, error = _args(request)
        if error:
            return error
        result = services.generate(request.user, farm=farm, crop=crop)
        result["actions"] = FarmActionSerializer(
            result["actions"], many=True, context={"request": request}).data
        return Response({"success": True, **result}, status=201)


class ActionListView(APIView):
    """`GET /api/v1/planner/actions/` - this account's actions, including decided history."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        farm, crop, error = _args(request)
        if error:
            return error
        queryset = services.list_actions(
            request.user, farm=farm, crop=crop, status=request.query_params.get("status"))
        paginator = StandardResultsPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = FarmActionSerializer(page, many=True, context={"request": request})
        if page is not None:
            return paginator.get_paginated_response(serializer.data)
        return Response(serializer.data)


class _ActionDetailView(APIView):
    """Shared lookup: the caller's own action or a 404."""

    permission_classes = [IsAuthenticated]

    def _load(self, request, pk):
        denied = farmer_gate(request)
        if denied:
            return None, denied
        action = services.get_action(request.user, pk)
        if action is None:
            return None, api_error_response(
                "not_found", "No action with that id belongs to you.", status_code=404)
        return action, None


class ActionDetailView(_ActionDetailView):
    """`GET /api/v1/planner/actions/{id}/`."""

    def get(self, request, pk):
        action, error = self._load(request, pk)
        if error:
            return error
        return Response(FarmActionSerializer(action, context={"request": request}).data)


class AcceptView(_ActionDetailView):
    """`POST /api/v1/planner/actions/{id}/accept/` - turns the suggestion into a calendar task."""

    def post(self, request, pk):
        action, error = self._load(request, pk)
        if error:
            return error
        try:
            updated = services.accept(request.user, action,
                                      due_date=_body(request).get("due_date"),
                                      note=_body(request).get("note", ""))
        except services.PlannerError as exc:
            return _fail(exc)
        return Response({"success": True,
                         "message": "Accepted - a calendar task was created.",
                         "action": FarmActionSerializer(updated, context={"request": request}).data})


class DismissView(_ActionDetailView):
    """`POST /api/v1/planner/actions/{id}/dismiss/` - suppress the suggestion."""

    def post(self, request, pk):
        action, error = self._load(request, pk)
        if error:
            return error
        reason = str(_body(request).get("reason") or "").strip()
        if not reason:
            return api_error_response(
                "reason_required",
                "Tell the planner why you are dismissing this so it can leave it out next time.",
                status_code=400)
        try:
            updated = services.dismiss(request.user, action, reason)
        except services.PlannerError as exc:
            return _fail(exc)
        return Response({"success": True,
                         "message": "Dismissed. The planner will not re-suggest this for now.",
                         "action": FarmActionSerializer(updated, context={"request": request}).data})


class ScheduleView(_ActionDetailView):
    """`POST /api/v1/planner/actions/{id}/schedule/` - park it on a date; accept still creates the task."""

    def post(self, request, pk):
        action, error = self._load(request, pk)
        if error:
            return error
        body = _body(request)
        try:
            updated = services.schedule(request.user, action,
                                        body.get("date") or body.get("scheduled_for"),
                                        body.get("note", ""))
        except services.PlannerError as exc:
            return _fail(exc)
        return Response({"success": True,
                         "message": f"Scheduled for {updated.scheduled_for.isoformat()}.",
                         "action": FarmActionSerializer(updated, context={"request": request}).data})


class ReopenView(_ActionDetailView):
    """`POST /api/v1/planner/actions/{id}/reopen/` - bring a dismissed or expired suggestion back."""

    def post(self, request, pk):
        action, error = self._load(request, pk)
        if error:
            return error
        try:
            updated = services.reopen(request.user, action)
        except services.PlannerError as exc:
            return _fail(exc)
        return Response({"success": True,
                         "message": "Reopened as a suggestion.",
                         "action": FarmActionSerializer(updated, context={"request": request}).data})


class OutcomeView(_ActionDetailView):
    """`POST /api/v1/planner/actions/{id}/outcome/` - record what actually happened."""

    def post(self, request, pk):
        action, error = self._load(request, pk)
        if error:
            return error
        body = _body(request)
        try:
            updated = services.record_outcome(request.user, action,
                                              body.get("outcome"), body.get("note", ""))
        except services.PlannerError as exc:
            return _fail(exc)
        return Response({"success": True,
                         "message": "Outcome recorded. The next plan quotes it on that card.",
                         "action": FarmActionSerializer(updated, context={"request": request}).data})


class SourcesView(APIView):
    """`GET /api/v1/planner/sources/` - the transparency panel: tables read and rows found."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        farm, _crop, error = _args(request)
        if error:
            return error
        from django.utils import timezone

        payload = services.sources(request.user, farm)
        return Response({"success": True, "generated_at": timezone.now(),
                        "farm": farm.pk if farm else None, **payload})


class OutcomesView(APIView):
    """`GET /api/v1/planner/outcomes/` - acceptance and outcome report over the caller's own rows."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        farm, _crop, error = _args(request)
        if error:
            return error
        return Response({"success": True, **services.outcome_report(request.user, farm=farm)})


class PlannerOptionsView(APIView):
    """`GET /api/v1/planner/options/` - the picklists the page needs, from this farmer's rows."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        denied = farmer_gate(request)
        if denied:
            return denied
        from crops.models import Crop

        farms = [{"id": farm.pk, "name": farm.name, "village": farm.village,
                  "area": str(farm.area), "area_unit": farm.area_unit}
                 for farm in services.owned_farms(request.user)]
        crops = [{"id": crop.pk, "crop_name": crop.crop_name, "variety": crop.variety,
                  "status": crop.status, "status_display": crop.get_status_display(),
                  "farm": crop.farm_id, "farm_name": crop.farm.name,
                  "planted_date": crop.planted_date,
                  "expected_harvest_date": crop.expected_harvest_date}
                 for crop in Crop.objects.filter(farm__owner=request.user).select_related(
                     "farm", "farm__owner")[:200]]
        return Response({
            "success": True,
            "farms": farms,
            "crops": crops,
            "statuses": [{"value": value, "label": label}
                         for value, label in FarmAction.Status.choices],
            "outcomes": [{"value": value, "label": label}
                         for value, label in FarmAction.Outcome.choices],
            "priorities": [{"value": value, "label": label}
                           for value, label in FarmAction.Priority.choices],
            "rule_version": services.RULE_VERSION,
        })
