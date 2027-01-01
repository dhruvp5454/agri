from django.urls import path

from recommendations.views import CropPredictView, CropRecommendationHistoryView

urlpatterns = [
    path("recommendations/predict/", CropPredictView.as_view(), name="crop-recommendation-predict"),
    path("recommendations/", CropRecommendationHistoryView.as_view(), name="crop-recommendation-history"),
]
