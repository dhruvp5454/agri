from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_engine.crop_recommendation import predictor
from core.exceptions import ServiceUnavailableError, api_error_response
from core.permissions import IsFarmer
from recommendations.models import CropRecommendation
from recommendations.serializers import CropPredictSerializer, CropRecommendationSerializer
from recommendations.services import recommend


class CropPredictView(APIView):
    """POST /api/v1/recommendations/predict/ - AI crop recommendation + history.

    Returns real `predict_proba` probabilities. If the model artifacts are missing the
    request fails honestly with HTTP 503 (`service_unavailable`) instead of guessing.
    """

    permission_classes = [IsAuthenticated, IsFarmer]

    def post(self, request):
        serializer = CropPredictSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        # The predictor re-validates names/order/ranges; any ValueError becomes a 400.
        try:
            record, outcome = recommend(
                farmer=request.user,
                features=serializer.features(),
                farm=serializer.validated_data.get("farm"),
                top_n=serializer.validated_data.get("top_n", predictor.TOP_N),
            )
        except ServiceUnavailableError as exc:
            # Honest 503 with the documented `service_unavailable` code.
            return api_error_response(
                "service_unavailable", str(exc.detail),
                {"model": "crop_recommendation"}, status_code=503,
            )
        except ValueError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(
            {
                "success": True,
                "id": record.id,
                "results": outcome["results"],
                "recommendation": outcome["recommendation"],
                "confidence": outcome["confidence"],
                "model_version": outcome["model_version"],
                "model_accuracy": outcome["model_accuracy"],
                "created_at": record.created_at,
            },
            status=status.HTTP_200_OK,
        )


class CropRecommendationHistoryView(ListAPIView):
    """GET /api/v1/recommendations/ - the authenticated farmer's own prediction history."""

    permission_classes = [IsAuthenticated, IsFarmer]
    serializer_class = CropRecommendationSerializer

    def get_queryset(self):
        queryset = (
            CropRecommendation.objects
            .filter(farmer=self.request.user)
            .select_related("farm", "farmer")
        )
        params = self.request.query_params
        farm = params.get("farm")
        if farm:
            queryset = queryset.filter(farm_id=farm)
        crop = params.get("crop")
        if crop:
            queryset = queryset.filter(recommended_crop__iexact=crop.strip())
        date_from = params.get("date_from")
        if date_from:
            queryset = queryset.filter(created_at__date__gte=date_from)
        date_to = params.get("date_to")
        if date_to:
            queryset = queryset.filter(created_at__date__lte=date_to)
        return queryset
