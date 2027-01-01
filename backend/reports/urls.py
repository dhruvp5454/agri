from django.urls import path
from rest_framework.routers import DefaultRouter

from reports.views import (CropPerformanceReportView, FarmSummaryReportView,
                           FinancialReportView, ReportRunViewSet)

router = DefaultRouter()
router.register("reports", ReportRunViewSet, basename="report-run")

urlpatterns = [
    path("reports/farm-summary/", FarmSummaryReportView.as_view(), name="report-farm-summary"),
    path("reports/financial/", FinancialReportView.as_view(), name="report-financial"),
    path("reports/crop-performance/", CropPerformanceReportView.as_view(), name="report-crop-performance"),
] + router.urls
