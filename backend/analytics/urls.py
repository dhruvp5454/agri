from django.urls import path

from analytics.views import ByCropView, ByFarmView, MonthlyView, SummaryView, YearlyView

urlpatterns = [
    path("analytics/summary/", SummaryView.as_view(), name="analytics-summary"),
    path("analytics/monthly/", MonthlyView.as_view(), name="analytics-monthly"),
    path("analytics/by-farm/", ByFarmView.as_view(), name="analytics-by-farm"),
    path("analytics/by-crop/", ByCropView.as_view(), name="analytics-by-crop"),
    path("analytics/yearly/", YearlyView.as_view(), name="analytics-yearly"),
]
