"""Inference service for the crop recommender (used by the `recommendations` API).

Loads the artifacts written by `train.py` from `settings.CROP_MODEL_DIR`, validates the
incoming feature names/order/ranges, and returns the top-N crops with real probabilities
from `predict_proba`.

Honesty contract: if the artifacts are missing (or were trained with a different feature
order), this raises `core.exceptions.ServiceUnavailableError` -> HTTP 503. It never
falls back to a hard-coded or "rule of thumb" answer.
"""
from __future__ import annotations

import json
import math
import threading
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping, NamedTuple

from django.conf import settings

from core.exceptions import ServiceUnavailableError

FEATURE_ORDER: list[str] = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]

#: Input guard-rails enforced here (and mirrored by the API serializer). Anything
#: outside these windows is physically meaningless for a soil/climate recommendation.
FEATURE_RANGES: dict[str, tuple[float, float]] = {
    "N": (0.0, 200.0),
    "P": (0.0, 200.0),
    "K": (0.0, 250.0),
    "temperature": (-5.0, 60.0),
    "humidity": (0.0, 100.0),
    "ph": (0.0, 14.0),
    "rainfall": (0.0, 500.0),
}

MODEL_FILENAME = "crop_model.joblib"
ENCODER_FILENAME = "label_encoder.joblib"
META_FILENAME = "model_meta.json"

TOP_N = 3
MISSING_MODEL_MESSAGE = "No trained crop model found. Run: python manage.py train_crop_model"


class CropModelUnavailable(ServiceUnavailableError):
    """The crop model artifacts are missing or inconsistent."""

    default_detail = MISSING_MODEL_MESSAGE
    default_code = "service_unavailable"


class Bundle(NamedTuple):
    model: Any
    encoder: Any
    meta: dict
    dir: Path


_cache: Bundle | None = None
_lock = threading.Lock()


def get_model_dir() -> Path:
    """Artifact directory for the crop model (project-relative, never cwd-dependent)."""
    return Path(settings.CROP_MODEL_DIR)


def artifact_paths(directory: Path | None = None) -> dict[str, Path]:
    directory = Path(directory if directory is not None else get_model_dir())
    return {
        "model": directory / MODEL_FILENAME,
        "encoder": directory / ENCODER_FILENAME,
        "meta": directory / META_FILENAME,
    }


def model_available() -> bool:
    """True only when all three artifacts exist and the meta matches this feature order."""
    paths = artifact_paths()
    if not (paths["model"].is_file() and paths["encoder"].is_file()):
        return False
    try:
        meta = json.loads(paths["meta"].read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return meta.get("feature_order") == FEATURE_ORDER


def invalidate_cache() -> None:
    """Drop the loaded bundle (used after retraining and by tests)."""
    global _cache
    with _lock:
        _cache = None


def load_bundle() -> Bundle:
    """Load + cache the model artifacts, raising 503-compatible errors when unusable."""
    global _cache
    if _cache is not None:
        return _cache
    with _lock:
        if _cache is not None:
            return _cache
        paths = artifact_paths()
        missing = [p.name for p in (paths["model"], paths["encoder"]) if not p.is_file()]
        if missing:
            raise CropModelUnavailable(MISSING_MODEL_MESSAGE)
        try:
            import joblib

            model = joblib.load(paths["model"])
            encoder = joblib.load(paths["encoder"])
            meta = json.loads(paths["meta"].read_text(encoding="utf-8")) if paths["meta"].is_file() else {}
        except CropModelUnavailable:
            raise
        except Exception as exc:  # corrupt artifact / unreadable json
            raise CropModelUnavailable(
                f"Crop model artifacts could not be loaded ({exc.__class__.__name__}: {exc}). "
                "Run: python manage.py train_crop_model"
            ) from exc

        stored_order = meta.get("feature_order")
        if stored_order and stored_order != FEATURE_ORDER:
            raise CropModelUnavailable(
                "The stored crop model was trained on a different feature order "
                f"({stored_order}). Run: python manage.py train_crop_model"
            )
        _cache = Bundle(model=model, encoder=encoder, meta=meta, dir=paths["model"].parent)
        return _cache


def _as_float(name: str, value: Any) -> float:
    if isinstance(value, Decimal):
        value = float(value)
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a number.") from exc
    if math.isnan(number) or math.isinf(number):
        raise ValueError(f"{name} must be a finite number.")
    return number


def validate_features(features: Mapping[str, Any]) -> list[float]:
    """Return the feature vector in FEATURE_ORDER.

    Raises ValueError for unknown/missing names, non-numeric values and any value
    outside FEATURE_RANGES.
    """
    if features is None:
        raise ValueError("Feature values are required.")
    if not isinstance(features, Mapping):
        raise ValueError("Features must be provided as a flat name/value mapping.")

    keys = set(features)
    unknown = sorted(keys - set(FEATURE_ORDER))
    if unknown:
        raise ValueError(f"Unknown feature(s): {', '.join(unknown)}.")
    missing = [name for name in FEATURE_ORDER if name not in keys]
    if missing:
        raise ValueError(f"Missing feature(s): {', '.join(missing)}.")

    vector: list[float] = []
    for name in FEATURE_ORDER:
        number = _as_float(name, features[name])
        lo, hi = FEATURE_RANGES[name]
        if not (lo <= number <= hi):
            raise ValueError(f"{name} must be between {lo} and {hi}.")
        vector.append(number)
    return vector


def predict_top(features: Mapping[str, Any], top_n: int = TOP_N) -> dict:
    """Return the top-N crop recommendations with real predicted probabilities.

    `features` keys must be exactly FEATURE_ORDER.
    """
    vector = validate_features(features)
    bundle = load_bundle()

    n_features = getattr(bundle.model, "n_features_in_", len(FEATURE_ORDER))
    if n_features != len(vector):
        raise CropModelUnavailable(
            f"The stored crop model expects {n_features} features but {len(vector)} were supplied. "
            "Run: python manage.py train_crop_model"
        )

    probabilities = bundle.model.predict_proba([vector])[0]
    try:
        classes = [str(label) for label in bundle.encoder.inverse_transform(bundle.model.classes_)]
    except Exception:  # encoder/model class mismatch
        classes = [str(label) for label in bundle.model.classes_]
    if len(classes) != len(probabilities):
        classes = [str(label) for label in bundle.model.classes_]

    ranked = sorted(zip(classes, probabilities), key=lambda row: (-float(row[1]), row[0]))
    results = [
        {"crop": crop, "confidence": round(float(probability), 4)}
        for crop, probability in ranked[: max(1, int(top_n))]
    ]
    return {
        "results": results,
        "recommendation": results[0]["crop"],
        "confidence": results[0]["confidence"],
        "model_version": bundle.meta.get("model_version", "unknown"),
        "model_accuracy": bundle.meta.get("accuracy"),
        "probabilities": {crop: round(float(probability), 4) for crop, probability in ranked},
    }


def expected_classes() -> list[str]:
    """Crop labels the installed model can output ([] when nothing is installed)."""
    if not model_available():
        return []
    return list(load_bundle().meta.get("classes") or [])
