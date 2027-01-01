"""AI farm action planner - API routes.

The plan is a computation over the farmer's rows plus the decisions they made, so these are
explicit `path()` entries under `/api/v1/planner/` (the house convention for a resource that is
not a plain CRUD table), each with its trailing slash.
"""
from django.urls import path

from action_planner.views import (
    AcceptView,
    ActionDetailView,
    ActionListView,
    DismissView,
    GenerateView,
    OutcomesView,
    OutcomeView,
    PlanView,
    PlannerOptionsView,
    ReopenView,
    ScheduleView,
    SourcesView,
)

urlpatterns = [
    path("planner/plan/", PlanView.as_view(), name="planner-plan"),
    path("planner/generate/", GenerateView.as_view(), name="planner-generate"),
    path("planner/actions/", ActionListView.as_view(), name="planner-actions"),
    path("planner/actions/<int:pk>/", ActionDetailView.as_view(), name="planner-action-detail"),
    path("planner/actions/<int:pk>/accept/", AcceptView.as_view(), name="planner-action-accept"),
    path("planner/actions/<int:pk>/dismiss/", DismissView.as_view(), name="planner-action-dismiss"),
    path("planner/actions/<int:pk>/schedule/", ScheduleView.as_view(), name="planner-action-schedule"),
    path("planner/actions/<int:pk>/reopen/", ReopenView.as_view(), name="planner-action-reopen"),
    path("planner/actions/<int:pk>/outcome/", OutcomeView.as_view(), name="planner-action-outcome"),
    path("planner/sources/", SourcesView.as_view(), name="planner-sources"),
    path("planner/outcomes/", OutcomesView.as_view(), name="planner-outcomes"),
    path("planner/options/", PlannerOptionsView.as_view(), name="planner-options"),
]
