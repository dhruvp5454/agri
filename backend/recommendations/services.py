"""Service layer for AI crop recommendations.

Keeps the HTTP layer free of model plumbing: this is the only place that talks to
`ai_engine.crop_recommendation.predictor` and writes history rows.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Mapping

from ai_engine.crop_recommendation import predictor
from core.exceptions import ServiceUnavailableError
from recommendations.models import CropRecommendation

#: API/model feature name -> CropRecommendation column.
FEATURE_FIELDS: dict[str, str] = {
    "N": "nitrogen",
    "P": "phosphorus",
    "K": "potassium",
    "temperature": "temperature",
    "humidity": "humidity",
    "ph": "soil_ph",
    "rainfall": "rainfall",
}


def _to_number(value: Any) -> float:
    return float(value) if isinstance(value, (Decimal, int, float)) else float(str(value))


def model_available() -> bool:
    return predictor.model_available()


def recommend(farmer, features: Mapping[str, Any], farm=None,
              top_n: int = predictor.TOP_N) -> tuple[CropRecommendation, dict]:
    """Predict the top-N crops and persist the result in the farmer's history.

    Raises `ServiceUnavailableError` (HTTP 503) when no trained model is present and
    `ValueError` when a feature is outside the model's accepted ranges.
    """
    if not predictor.model_available():
        raise ServiceUnavailableError(predictor.MISSING_MODEL_MESSAGE)

    outcome = predictor.predict_top(features, top_n=top_n)

    row_values = {
        FEATURE_FIELDS[name]: Decimal(str(features[name]))
        for name in FEATURE_FIELDS
    }
    record = CropRecommendation.objects.create(
        farmer=farmer,
        farm=farm,
        inputs={name: _to_number(features[name]) for name in FEATURE_FIELDS},
        top_recommendations=outcome["results"],
        recommended_crop=outcome["recommendation"],
        model_version=outcome["model_version"],
        **row_values,
    )
    return record, outcome
