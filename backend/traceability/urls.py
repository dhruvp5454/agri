"""Crop traceability - API routes.

`batches/` is the farmer's own workspace; `lookup/` and `public/{code}/` are the two
credential-free surfaces a QR scan reaches, which is why they are plain paths next to the
router rather than actions on the viewset.
"""
from django.urls import path
from rest_framework.routers import DefaultRouter

from traceability.views import (BatchEventCheckView, ProduceBatchViewSet, PublicBatchView,
                                TraceLookupView, TraceSummaryView)

router = DefaultRouter()
router.register(r"traceability/batches", ProduceBatchViewSet, basename="producebatch")

urlpatterns = [
    path("traceability/lookup/", TraceLookupView.as_view(), name="trace-lookup"),
    path("traceability/summary/", TraceSummaryView.as_view(), name="trace-summary"),
    # The passport's one write: an administrator records that this entry was compared with the
    # lot's own records. Longer than the router's `batches/{id}/events/`, and listed first, so
    # the two never compete for the same URL.
    path("traceability/batches/<int:batch_id>/events/<int:event_id>/check/",
         BatchEventCheckView.as_view(), name="trace-event-check"),
    # The code carries no slash (`normalize_code` strips a pasted URL down to its last
    # segment), so `<str:code>` is enough and never swallows the rest of the path.
    path("traceability/public/<str:code>/", PublicBatchView.as_view(), name="trace-public"),
] + router.urls
