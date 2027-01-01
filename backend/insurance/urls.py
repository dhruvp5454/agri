"""Crop insurance routes, all under the existing `/api/v1/` include."""
from django.urls import path
from rest_framework.routers import DefaultRouter

from insurance.views import (ClaimDocumentViewSet, InsuranceClaimViewSet,
                             InsurancePolicyViewSet, InsuranceSummaryView)

router = DefaultRouter()
router.register(r"insurance/policies", InsurancePolicyViewSet, basename="insurance-policy")
router.register(r"insurance/claims", InsuranceClaimViewSet, basename="insurance-claim")
# The claim-actions (`submit` / `withdraw` / `request-review` / `settle` / `decline` /
# `close`), the nested `claims/{id}/documents/` list+upload and `claims/{id}/timeline/` are
# detail actions on the claim viewset, so they need no extra route here.
router.register(r"insurance/claim-documents", ClaimDocumentViewSet,
                basename="insurance-claim-document")

urlpatterns = [
    path("insurance/summary/", InsuranceSummaryView.as_view(), name="insurance-summary"),
] + router.urls
