from django.urls import path

from disease_detection.views import DiseasePredictView, PredictionHistoryView

urlpatterns = [
    path("disease-detection/predict/", DiseasePredictView.as_view(), name="disease-predict"),
    path("disease-detection/history/", PredictionHistoryView.as_view(), name="disease-history"),
]
