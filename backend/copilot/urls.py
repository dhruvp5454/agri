"""AI farm copilot - API routes.

The copilot's read endpoints (`brief`, `checklist`, `sources`) are live computations rather
than rows in a table, so they are plain `path()` entries, not router viewsets. The one thing
that is stored - saved briefs - follows the house trailing-slash convention through explicit
paths too, so every copilot endpoint sits cleanly under `/api/v1/copilot/`.
"""
from django.urls import path

from copilot.views import BriefDetailView, BriefView, BriefsView, ChecklistView, SourcesView

urlpatterns = [
    path("copilot/brief/", BriefView.as_view(), name="copilot-brief"),
    path("copilot/briefs/", BriefsView.as_view(), name="copilot-briefs"),
    path("copilot/briefs/<int:pk>/", BriefDetailView.as_view(), name="copilot-brief-detail"),
    path("copilot/checklist/", ChecklistView.as_view(), name="copilot-checklist"),
    path("copilot/sources/", SourcesView.as_view(), name="copilot-sources"),
]
