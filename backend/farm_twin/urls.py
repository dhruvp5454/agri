"""Farm digital twin - API routes.

The twin is a derived read model rather than a table, so these are explicit `path()` entries
under `/api/v1/twin/` (the house convention for a resource that is not a plain CRUD viewset),
each with its trailing slash.
"""
from django.urls import path

from farm_twin.views import FarmIndexView, FarmTwinView, PlotDetailView

urlpatterns = [
    path("twin/", FarmIndexView.as_view(), name="twin-index"),
    path("twin/farm/", FarmTwinView.as_view(), name="twin-farm"),
    path("twin/plot/", PlotDetailView.as_view(), name="twin-plot"),
]
