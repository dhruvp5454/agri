"""Offline sync - API routes.

`offline/batches/` is a viewset (register, list, retrieve, complete); the nested replay-result
route and the read-only pending/changes/summary views are explicit paths so a two-segment
detail URL like `batches/{id}/mutations/{client_mutation_id}/result/` maps cleanly.
"""
from django.urls import path
from rest_framework.routers import DefaultRouter

from offline.views import BatchViewSet, ChangesView, PendingView, SummaryView, SyncResultView

router = DefaultRouter()
router.register("offline/batches", BatchViewSet, basename="syncbatch")

urlpatterns = [
    path("offline/pending/", PendingView.as_view(), name="offline-pending"),
    path("offline/changes/", ChangesView.as_view(), name="offline-changes"),
    path("offline/summary/", SummaryView.as_view(), name="offline-summary"),
    path("offline/batches/<int:pk>/mutations/<str:client_mutation_id>/result/",
         SyncResultView.as_view(), name="offline-mutation-result"),
] + router.urls
