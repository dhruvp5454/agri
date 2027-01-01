"""Risk & yield planning - API routes."""
from django.urls import path
from rest_framework.routers import DefaultRouter

from planning.views import (
    HarvestEntryViewSet,
    PlanningOverviewView,
    RiskFlagViewSet,
    SeasonPlanViewSet,
)

router = DefaultRouter()
router.register("planning/plans", SeasonPlanViewSet, basename="seasonplan")
router.register("planning/harvest-entries", HarvestEntryViewSet, basename="harvestentry")
router.register("planning/risk-flags", RiskFlagViewSet, basename="riskflag")

urlpatterns = [
    path("planning/overview/", PlanningOverviewView.as_view(), name="planning-overview"),
] + router.urls
