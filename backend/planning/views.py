"""Planning API views. Reads are tenant-scoped here; every write goes through services.

Permission model (Django enforces this - React hiding a button is decoration):

* writes require an approved Farmer workspace grant. An account outside it gets a 403
  with the code ``workspace_not_granted`` - the envelope every AgriSathi client already
  understands (raised as an APIException-style PermissionDenied with an explicit `code`,
  so `core.exceptions.api_exception_handler` surfaces that code, not the generic one);
* every queryset is filtered to ``farmer=request.user`` (platform admins may read
  everything for oversight), so another farmer's row is a 404 - never a 403 that leaks
  existence;
* the services re-check ownership on the locked row before touching it.
"""
from django.db.models import Count, Q, Sum
from rest_framework import views, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission, IsAuthenticated, SAFE_METHODS
from rest_framework.response import Response

from accounts.models import Role
from accounts.services import has_role, is_platform_admin
from core.exceptions import api_error_response
from planning import services
from planning.models import HarvestEntry, RiskFlag, SeasonPlan
from planning.serializers import HarvestEntrySerializer, RiskFlagSerializer, SeasonPlanSerializer


class FarmerWorkspaceWrites(BasePermission):
    """Unsafe methods require an approved Farmer grant; reads are tenant-scoped anyway."""

    message = ("Writes in the planner belong to the Farmer workspace. Your account does "
               "not hold an approved Farmer grant.")

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return has_role(request.user, Role.FARMER)


class WorkspaceCode403Mixin:
    """Turn the workspace refusal into the client-known ``workspace_not_granted`` code.

    ``core.exceptions.api_exception_handler`` cannot see the code carried by a raised
    PermissionDenied, so the view returns the standard envelope itself - the same
    pattern ``accounts`` and ``dashboards`` use.
    """

    def handle_exception(self, exc):
        if (isinstance(exc, PermissionDenied)
                and getattr(exc, "default_code", None) == "permission_denied"
                and self.request.method not in SAFE_METHODS
                and not has_role(self.request.user, Role.FARMER)):
            return api_error_response(
                "workspace_not_granted", str(exc.detail), status_code=403)
        return super().handle_exception(exc)


def _annotate_plans(qs):
    """One query for the list page's derived columns; the serializer prefers these."""
    return qs.annotate(
        actual_q=Sum("harvest_entries__quantity_quintal"),
        entry_count=Count("harvest_entries", distinct=True),
        open_flag_count=Count("risk_flags", filter=Q(risk_flags__status__in=[
            RiskFlag.Status.OPEN, RiskFlag.Status.ACKNOWLEDGED]), distinct=True),
    )


class SeasonPlanViewSet(WorkspaceCode403Mixin, viewsets.ModelViewSet):
    """/api/v1/planning/plans/ - farmer-scoped CRUD + compute / refresh-risks / compare /
    activate / close."""

    serializer_class = SeasonPlanSerializer
    permission_classes = [IsAuthenticated, FarmerWorkspaceWrites]

    def get_queryset(self):
        qs = SeasonPlan.objects.select_related("farm", "farmer")
        if not is_platform_admin(self.request.user):
            qs = qs.filter(farmer=self.request.user)
        params = self.request.query_params
        if params.get("farm"):
            qs = qs.filter(farm_id=params["farm"])
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("season"):
            qs = qs.filter(season=params["season"])
        search = params.get("search")
        if search:
            qs = qs.filter(Q(crop_name__icontains=search) | Q(variety__icontains=search))
        return _annotate_plans(qs).order_by("-created_at")

    def _serialize(self, plan):
        """Re-read through the annotated queryset so derived fields cost no extra queries."""
        fresh = self.get_queryset().filter(pk=plan.pk).first() or plan
        return SeasonPlanSerializer(fresh, context={"request": self.request}).data

    def retrieve(self, request, *args, **kwargs):
        return Response(self._serialize(self.get_object()))

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        plan = services.create_plan(actor=request.user, data=serializer.validated_data)
        return Response(self._serialize(plan), status=201)

    def update(self, request, *args, **kwargs):
        plan = self.get_object()
        serializer = self.get_serializer(plan, data=request.data,
                                         partial=kwargs.pop("partial", False))
        serializer.is_valid(raise_exception=True)
        updated = services.update_plan(actor=request.user, plan_id=plan.pk,
                                       data=serializer.validated_data)
        return Response(self._serialize(updated))

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        plan = self.get_object()
        services.delete_plan(actor=request.user, plan_id=plan.pk)
        return Response(status=204)

    @action(detail=True, methods=["post"], url_path="compute")
    def compute(self, request, pk=None):
        plan = self.get_object()
        projection = services.compute_projection(plan_id=plan.pk, actor=request.user)
        return Response({"projection": projection, "plan": self._serialize(plan)})

    @action(detail=True, methods=["post"], url_path="refresh-risks")
    def refresh_risks(self, request, pk=None):
        plan = self.get_object()
        result = services.refresh_risk_flags(plan, request.user)
        return Response({
            "created": result["created"],
            "updated": result["updated"],
            "flags": RiskFlagSerializer(result["flags"], many=True,
                                        context={"request": request}).data,
            "plan": self._serialize(plan),
        })

    @action(detail=True, methods=["get"], url_path="compare")
    def compare(self, request, pk=None):
        plan = self.get_object()
        return Response(services.compare_plan_vs_actual(plan))

    @action(detail=True, methods=["post"], url_path="activate")
    def activate(self, request, pk=None):
        plan = self.get_object()
        return Response(self._serialize(
            services.activate_plan(actor=request.user, plan_id=plan.pk)))

    @action(detail=True, methods=["post"], url_path="close")
    def close(self, request, pk=None):
        plan = self.get_object()
        return Response(self._serialize(
            services.close_plan(actor=request.user, plan_id=plan.pk)))


class HarvestEntryViewSet(WorkspaceCode403Mixin, viewsets.ModelViewSet):
    """/api/v1/planning/harvest-entries/ - the farmer's own recorded harvests."""

    serializer_class = HarvestEntrySerializer
    permission_classes = [IsAuthenticated, FarmerWorkspaceWrites]

    def get_queryset(self):
        qs = HarvestEntry.objects.select_related("plan", "plan__farm", "plan__farmer")
        if not is_platform_admin(self.request.user):
            qs = qs.filter(plan__farmer=self.request.user)
        params = self.request.query_params
        if params.get("plan"):
            qs = qs.filter(plan_id=params["plan"])
        if params.get("farm"):
            qs = qs.filter(plan__farm_id=params["farm"])
        return qs.order_by("-recorded_on", "-created_at")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = services.create_harvest_entry(actor=request.user,
                                              data=serializer.validated_data)
        return Response(HarvestEntrySerializer(entry, context={"request": request}).data,
                        status=201)

    def update(self, request, *args, **kwargs):
        entry = self.get_object()
        serializer = self.get_serializer(entry, data=request.data,
                                         partial=kwargs.pop("partial", False))
        serializer.is_valid(raise_exception=True)
        updated = services.update_harvest_entry(actor=request.user, entry_id=entry.pk,
                                                data=serializer.validated_data)
        return Response(HarvestEntrySerializer(updated, context={"request": request}).data)

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        entry = self.get_object()
        services.delete_harvest_entry(actor=request.user, entry_id=entry.pk)
        return Response(status=204)


class RiskFlagViewSet(WorkspaceCode403Mixin, viewsets.ReadOnlyModelViewSet):
    """/api/v1/planning/risk-flags/ - list/retrieve plus acknowledge/resolve actions."""

    serializer_class = RiskFlagSerializer
    permission_classes = [IsAuthenticated, FarmerWorkspaceWrites]

    def get_queryset(self):
        qs = RiskFlag.objects.select_related("plan", "plan__farm", "plan__farmer", "farm")
        if not is_platform_admin(self.request.user):
            qs = qs.filter(Q(plan__farmer=self.request.user)
                           | Q(plan__isnull=True, farm__owner=self.request.user))
        params = self.request.query_params
        if params.get("plan"):
            qs = qs.filter(plan_id=params["plan"])
        if params.get("farm"):
            qs = qs.filter(farm_id=params["farm"])
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("severity"):
            qs = qs.filter(severity=params["severity"])
        if params.get("category"):
            qs = qs.filter(category=params["category"])
        return qs.order_by("-detected_on", "-created_at")

    @action(detail=True, methods=["post"], url_path="acknowledge")
    def acknowledge(self, request, pk=None):
        flag = self.get_object()
        updated = services.acknowledge_flag(actor=request.user, flag_id=flag.pk)
        return Response(RiskFlagSerializer(updated, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="resolve")
    def resolve(self, request, pk=None):
        flag = self.get_object()
        updated = services.resolve_flag(actor=request.user, flag_id=flag.pk,
                                        note=request.data.get("note", ""))
        return Response(RiskFlagSerializer(updated, context={"request": request}).data)


class PlanningOverviewView(views.APIView):
    """GET /api/v1/planning/overview/ - real aggregates over this account's own rows.

    Anything that cannot be computed from stored rows is null with a stated `reason`;
    zeros are honest zeros, never samples.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        admin = is_platform_admin(user)
        plans = SeasonPlan.objects.all() if admin else SeasonPlan.objects.filter(farmer=user)
        by_status = {value: 0 for value in SeasonPlan.Status.values}
        for row in plans.values("status").annotate(count=Count("id")):
            by_status[row["status"]] = row["count"]
        computed = plans.filter(computed_at__isnull=False)
        agg = computed.aggregate(
            projected_total_q=Sum("projected_total_q"),
            projected_low_q=Sum("projected_low_q"),
            projected_high_q=Sum("projected_high_q"),
        )
        flags = (RiskFlag.objects.all() if admin
                 else RiskFlag.objects.filter(Q(plan__farmer=user)
                                              | Q(plan__isnull=True, farm__owner=user)))
        open_flags = flags.exclude(status=RiskFlag.Status.RESOLVED)
        by_severity = {value: 0 for value in RiskFlag.Severity.values}
        for row in open_flags.values("severity").annotate(count=Count("id")):
            by_severity[row["severity"]] = row["count"]
        entries = HarvestEntry.objects.filter(plan__in=plans) if not admin \
            else HarvestEntry.objects.all()
        reason = None
        if agg["projected_total_q"] is None:
            reason = ("No projection has been computed yet. The planner will not put a "
                      "number on record that it has not derived from your own inputs - "
                      "use 'Recompute' on a plan to produce one.")
        return Response({
            "plans_total": plans.count(),
            "plans_by_status": by_status,
            "plans_computed": computed.count(),
            "projected_total_q": agg["projected_total_q"],
            "projected_low_q": agg["projected_low_q"],
            "projected_high_q": agg["projected_high_q"],
            "projected_reason": reason,
            "open_flags": open_flags.count(),
            "open_flags_by_severity": by_severity,
            "recent_flags": RiskFlagSerializer(
                open_flags.order_by("-detected_on", "-created_at")[:5], many=True,
                context={"request": request}).data,
            "harvest_records": entries.count(),
            "harvest_total_q": entries.aggregate(total=Sum("quantity_quintal"))["total"],
        })
