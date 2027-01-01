from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_engine.disease_detection import predictor
from ai_engine.disease_detection.preprocessor import ImageValidationError
from core.exceptions import api_error_response
from core.permissions import IsFarmer
from disease_detection import services
from disease_detection.models import Prediction
from disease_detection.serializers import DiseasePredictSerializer, PredictionSerializer

NOT_ANALYSED_MESSAGE = (
    "The photo was accepted but could not be turned into a diagnosis."
)


class DiseasePredictView(APIView):
    """POST /api/v1/disease-detection/predict/ (multipart: image, crop_hint?, top_n?).

    JPG/PNG/WEBP only, max 5 MB, content-validated. With no classifier installed the
    answer is an honest HTTP 503 (`service_unavailable`) - never a guessed disease.
    """

    permission_classes = [IsAuthenticated, IsFarmer]

    def post(self, request):
        serializer = DiseasePredictSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        upload = serializer.validated_data["image"]
        crop_hint = serializer.validated_data.get("crop_hint", "") or ""
        top_n = serializer.validated_data.get("top_n", predictor.TOP_N)

        try:
            record, outcome = services.analyse(
                farmer=request.user, upload=upload, crop_hint=crop_hint, top_n=top_n
            )
        except services.UnusableImageError as exc:
            # Stored with status=invalid_image so the attempt is visible in history.
            return api_error_response(
                "invalid_image", exc.message,
                {"id": exc.record.id if exc.record else None},
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        except services.DiseaseModelMissingError as exc:
            return api_error_response(
                "service_unavailable", str(exc.detail),
                {"status": Prediction.Status.MODEL_UNAVAILABLE, "docs": predictor.INSTALL_DOC},
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except (predictor.DiseaseModelUnavailable, predictor.ModelInterfaceError) as exc:
            return api_error_response(
                "service_unavailable", str(exc.detail) if hasattr(exc, "detail") else str(exc),
                {"status": Prediction.Status.MODEL_UNAVAILABLE},
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except ImageValidationError as exc:
            return api_error_response(
                "invalid_image", str(exc), {}, status_code=status.HTTP_400_BAD_REQUEST
            )

        return Response(
            {
                "success": True,
                "id": record.id,
                "status": record.status,
                "disease_name": outcome["disease_name"],
                "label": outcome["label"],
                "crop": outcome["crop"],
                "confidence": outcome["confidence"],
                "healthy": outcome["healthy"],
                "advice": outcome["advice"],
                "results": outcome["results"],
                "needs_review": outcome["needs_review"],
                "confidence_note": outcome["confidence_note"],
                "model_file": outcome["model_file"],
                "crop_hint": outcome["crop_hint"],
                "created_at": record.created_at,
            },
            status=status.HTTP_200_OK,
        )


class PredictionHistoryView(ListAPIView):
    """GET /api/v1/disease-detection/history/ - the farmer's own analysis history."""

    permission_classes = [IsAuthenticated, IsFarmer]
    serializer_class = PredictionSerializer

    def get_queryset(self):
        queryset = Prediction.objects.filter(farmer=self.request.user)
        params = self.request.query_params
        state = params.get("status")
        if state:
            queryset = queryset.filter(status=state)
        crop = params.get("crop")
        if crop:
            queryset = queryset.filter(crop_hint__icontains=crop.strip())
        search = params.get("search")
        if search:
            queryset = queryset.filter(disease_name__icontains=search.strip())
        date_from = params.get("date_from")
        if date_from:
            queryset = queryset.filter(created_at__date__gte=date_from)
        date_to = params.get("date_to")
        if date_to:
            queryset = queryset.filter(created_at__date__lte=date_to)
        return queryset
