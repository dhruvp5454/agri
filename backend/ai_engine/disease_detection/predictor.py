"""Plant-disease prediction service.

Looks in `settings.DISEASE_MODEL_DIR` for one of the three supported artifacts and
adapts it to a single `predict(image)` interface:

    disease_model.pt       TorchScript image classifier (preferred - PyTorch)
    disease_model.joblib   scikit-learn estimator / pipeline fitted on image
                           features (or on flattened 224x224x3 arrays)
    disease_model.h5       Keras/TF image classifier

There is NO built-in model in this repository. `model_available()` returns False
and `predict()` raises `DiseaseModelUnavailable` (HTTP 503) until a real classifier
is placed there - see `install_model.md` for how to train one. This module never
returns a made-up disease, never echoes the crop hint back as a diagnosis, and
never reports a "healthy" result just because nothing matched.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Mapping

import numpy as np
from django.conf import settings

from core.exceptions import ServiceUnavailableError
from ai_engine.disease_detection import labels as label_catalog
from ai_engine.disease_detection.preprocessor import (
    MODEL_INPUT_SIZE,
    ImageValidationError,
    array_for_framework,
    preprocess_image,
)

JOBLIB_FILENAME = "disease_model.joblib"
H5_FILENAME = "disease_model.h5"
PT_FILENAME = "disease_model.pt"
META_FILENAME = "disease_model_meta.json"
INSTALL_DOC = "backend/ai_engine/disease_detection/install_model.md"

NO_MODEL_MESSAGE = (
    "No plant-disease model is installed, so AgriSathi cannot analyse this photo. "
    f"Train/place a real classifier as described in {INSTALL_DOC}."
)
TOP_N = 3
MIN_CONFIDENCE_HINT = 0.40  # below this the API marks the result 'needs review'


class DiseaseModelUnavailable(ServiceUnavailableError):
    """No usable disease-classifier artifact is installed (honest 503)."""

    default_detail = NO_MODEL_MESSAGE
    default_code = "service_unavailable"


class ModelInterfaceError(RuntimeError):
    """An installed artifact does not match the documented adapter contract."""


def get_model_dir() -> Path:
    return Path(settings.DISEASE_MODEL_DIR)


def artifact_paths(directory: Path | None = None) -> dict[str, Path]:
    directory = Path(directory if directory is not None else get_model_dir())
    return {
        "pt": directory / PT_FILENAME,
        "joblib": directory / JOBLIB_FILENAME,
        "h5": directory / H5_FILENAME,
        "meta": directory / META_FILENAME,
    }


def find_model_file(directory: Path | None = None) -> Path | None:
    """First installed artifact (`.pt` wins, then `.joblib`, then `.h5`)."""
    paths = artifact_paths(directory)
    for key in ("pt", "joblib", "h5"):
        if paths[key].is_file():
            return paths[key]
    return None


def model_available() -> bool:
    return find_model_file() is not None


def load_meta() -> dict:
    path = artifact_paths()["meta"]
    if path.is_file():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
    return {}


# --------------------------------------------------------------------------- adapters
class BaseAdapter:
    """Minimal contract every adapter fulfils: `.predict(array) -> (labels, probs)`."""

    kind = "base"

    def __init__(self, path: Path):
        self.path = path
        self.label_ids: list[str] = []

    @property
    def filename(self) -> str:
        return self.path.name

    def predict(self, array: np.ndarray) -> tuple[list[str], np.ndarray]:
        raise NotImplementedError


class SklearnFeatureAdapter(BaseAdapter):
    """joblib artifact holding a scikit-learn estimator (or a dict bundle).

    Accepted shapes (documented in install_model.md):
      * `dict(model=..., labels=[...], layout="channels_last"|"channels_first",
              rescale=True|False)` - explicit bundle, preferred.
      * a bare estimator with `predict_proba` + `classes_` (labels taken from
        `classes_`, matched against the PlantVillage catalog).
    """

    kind = "sklearn"

    def __init__(self, path: Path):
        super().__init__(path)
        import joblib

        bundle = joblib.load(path)
        if isinstance(bundle, Mapping) and "model" in bundle:
            self.model = bundle["model"]
            self.label_ids = [str(x) for x in bundle.get("labels") or []]
            self.layout = str(bundle.get("layout", "channels_last"))
            self.rescale = bool(bundle.get("rescale", True))
        else:
            self.model = bundle
            self.label_ids = []
            self.layout = "channels_last"
            self.rescale = True
        if not hasattr(self.model, "predict_proba") and not hasattr(self.model, "predict"):
            raise ModelInterfaceError(
                f"{self.filename} holds a {type(self.model).__name__} without "
                "predict()/predict_proba(). See install_model.md."
            )
        if not self.label_ids:
            classes = getattr(self.model, "classes_", None)
            if classes is None:
                raise ModelInterfaceError(
                    f"{self.filename} exposes neither classes_ nor a labels list; "
                    "store it as a dict bundle with `labels`. See install_model.md."
                )
            self.label_ids = [str(c) for c in classes]

    def predict(self, array: np.ndarray) -> tuple[list[str], np.ndarray]:
        X = array_for_framework(array, layout=self.layout, rescale=self.rescale)
        if hasattr(self.model, "predict_proba"):
            probs = np.asarray(self.model.predict_proba(X)[0], dtype=float)
        else:  # hard labels only -> one-hot (documented as a weaker adapter)
            predicted = str(self.model.predict(X)[0])
            probs = np.array([1.0 if str(c) == predicted else 0.0 for c in self.label_ids])
        return self.label_ids, probs


class KerasH5Adapter(BaseAdapter):
    """`.h5` Keras/TF classifier; the framework is imported lazily so the project
    keeps working (with an honest 503) while TensorFlow is not installed."""

    kind = "keras"

    def __init__(self, path: Path):
        super().__init__(path)
        try:
            from tensorflow import keras  # type: ignore
        except ImportError as exc:  # pragma: no cover - TF is an optional extra
            raise DiseaseModelUnavailable(
                f"{self.filename} was found but TensorFlow/Keras is not installed in this "
                "environment, so the photo cannot be analysed. "
                "Install the pinned tensorflow package or replace the artifact with the "
                f"joblib form. ({exc})"
            ) from exc

        self.model = keras.models.load_model(path, compile=False)
        meta = load_meta()
        self.label_ids = [str(x) for x in (meta.get("labels") or [])]
        if not self.label_ids:
            raise ModelInterfaceError(
                f"{self.filename} needs {META_FILENAME} with the ordered `labels` list "
                "matching the model's output classes. See install_model.md."
            )
        input_layer = getattr(getattr(self.model, "input", None), "shape", None)
        self.channels_first = bool(input_layer and len(input_layer) == 4 and input_layer[1] == 3)
        self.rescale = bool(meta.get("rescale", True))

    def predict(self, array: np.ndarray) -> tuple[list[str], np.ndarray]:
        layout = "channels_first" if self.channels_first else "channels_last"
        X = array_for_framework(array, layout=layout, rescale=self.rescale)
        raw = self.model.predict(X, verbose=0)
        probs = np.asarray(raw[0], dtype=float)
        if probs.ndim > 1:
            probs = probs.reshape(-1)
        total = float(probs.sum())
        if total > 0 and not np.isclose(total, 1.0):
            probs = probs / total  # make the report honest as a probability
        return self.label_ids, probs


class TorchScriptAdapter(BaseAdapter):
    """`.pt` TorchScript classifier from `manage.py train_disease_model --framework torch`.

    The artifact is a traced module whose `forward` takes a float32 tensor
    `(N, 3, H, W)` already scaled to 0-1 (exactly what
    `array_for_framework(..., layout="channels_first", rescale=True)` returns) and
    returns a softmax probability vector over the classes listed in
    `disease_model_meta.json`. Input normalisation is baked into the traced module,
    so no mean/std has to travel through this file.

    PyTorch is an intentional optional extra (like TensorFlow) so the rest of
    AgriSathi runs without the download; when it is missing this raises the honest
    503 instead of pretending.
    """

    kind = "torch"

    def __init__(self, path: Path):
        super().__init__(path)
        try:
            import torch  # type: ignore
        except ImportError as exc:  # pragma: no cover - torch is an optional extra
            raise DiseaseModelUnavailable(
                f"{self.filename} was found but PyTorch is not installed in this "
                "environment, so the photo cannot be analysed. Install it with "
                "`pip install torch torchvision` (the CPU build is enough). "
                f"({exc})"
            ) from exc
        self._torch = torch
        try:
            self.model = torch.jit.load(str(path), map_location="cpu")
        except Exception as exc:
            raise ModelInterfaceError(
                f"{self.filename} is not a loadable TorchScript module: {exc}"
            ) from exc
        self.model.eval()
        meta = load_meta()
        self.label_ids = [str(x) for x in (meta.get("labels") or [])]
        if not self.label_ids:
            raise ModelInterfaceError(
                f"{self.filename} needs {META_FILENAME} with the ordered `labels` list "
                "matching the model's output classes. See install_model.md."
            )
        self.layout = "channels_first"
        self.rescale = True

    def predict(self, array: np.ndarray) -> tuple[list[str], np.ndarray]:
        X = array_for_framework(array, layout=self.layout, rescale=self.rescale)
        tensor = self._torch.from_numpy(np.ascontiguousarray(X))
        with self._torch.no_grad():
            raw = self.model(tensor)
        probs = np.asarray(raw.detach().cpu().numpy(), dtype=float).reshape(-1)
        if probs.size != len(self.label_ids):
            raise ModelInterfaceError(
                f"{self.filename} returned {probs.size} scores for "
                f"{len(self.label_ids)} labels."
            )
        total = float(probs.sum())
        if total > 0 and not np.isclose(total, 1.0):
            probs = probs / total  # make the report honest as a probability
        return self.label_ids, probs


_ADAPTERS = {"joblib": SklearnFeatureAdapter, "h5": KerasH5Adapter, "torch": TorchScriptAdapter}

_cache: BaseAdapter | None = None
_lock = threading.Lock()


def invalidate_cache() -> None:
    global _cache
    with _lock:
        _cache = None


def load_adapter() -> BaseAdapter:
    """Load + cache the installed adapter; 503-compatible failure when absent."""
    global _cache
    if _cache is not None:
        return _cache
    with _lock:
        if _cache is not None:
            return _cache
        path = find_model_file()
        if path is None:
            raise DiseaseModelUnavailable(NO_MODEL_MESSAGE)
        kind = {".pt": "torch", ".joblib": "joblib"}.get(path.suffix, "h5")
        try:
            _cache = _ADAPTERS[kind](path)
        except DiseaseModelUnavailable:
            raise
        except ModelInterfaceError:
            raise
        except Exception as exc:
            raise ModelInterfaceError(
                f"Installed disease model {path.name} could not be loaded: {exc}"
            ) from exc
        return _cache


def supported_classes() -> list[str]:
    if not model_available():
        return []
    try:
        return list(load_adapter().label_ids)
    except (DiseaseModelUnavailable, ModelInterfaceError):
        return []


def normalize_id(value: str) -> str:
    return "".join(ch for ch in (value or "").lower() if ch.isalnum())


def _ranked(label_ids: list[str], probabilities: np.ndarray,
            crop_hint: str | None = None):
    """Rank classes as (catalog_entry|None, raw_label_id, probability).

    A crop hint only floats that crop's classes to the front - it never creates a
    label the model did not score and never changes the probabilities.
    """
    scored = [(label_catalog.get_label(str(lid)), str(lid), float(p))
              for lid, p in zip(label_ids, probabilities)]
    hinted_crops: set[str] = set()
    if crop_hint:
        hinted_crops = {normalize_id(entry.crop) for entry in label_catalog.labels_for_crop(crop_hint)}

    def sort_key(row):
        catalog, raw_id, probability = row
        crop = normalize_id(catalog.crop) if catalog is not None else ""
        outside_hint = 0 if (hinted_crops and crop in hinted_crops) else 1
        return (outside_hint, -probability, raw_id.lower())

    return sorted(scored, key=sort_key)


def predict(image: Any, filename: str | None = None, crop_hint: str | None = None,
            top_n: int = TOP_N) -> dict:
    """Predict from raw uploaded bytes.

    `image` may be `bytes` or a normalised uint8 array from `preprocess_image`.
    Raises `ImageValidationError` (bad photo), `DiseaseModelUnavailable` (no model),
    `ModelInterfaceError` (broken artifact). Never returns a fabricated result.
    """
    if isinstance(image, np.ndarray):
        array = image
        metadata: dict[str, Any] = {"preprocessed": True}
    else:
        array, metadata = preprocess_image(image, filename=filename, size=MODEL_INPUT_SIZE)

    adapter = load_adapter()
    label_ids, probabilities = adapter.predict(array)
    if len(label_ids) != len(probabilities):
        raise ModelInterfaceError(
            f"{adapter.filename} returned {len(probabilities)} probabilities for "
            f"{len(label_ids)} labels."
        )

    ranked = _ranked(label_ids, probabilities, crop_hint)[: max(1, int(top_n))]
    results = []
    for catalog, raw_id, probability in ranked:
        results.append({
            "label": catalog.id if catalog else raw_id,
            "disease": catalog.disease if catalog else label_catalog.pretty_name(raw_id),
            "crop": catalog.crop if catalog else "",
            "confidence": round(probability, 4),
            "healthy": bool(catalog and catalog.healthy),
        })

    top = results[0]
    raw_labels = {raw_id: round(probability, 4)
                  for _catalog, raw_id, probability in _ranked(label_ids, probabilities)}
    return {
        "disease_name": top["disease"],
        "label": top["label"],
        "crop": top["crop"],
        "confidence": top["confidence"],
        "healthy": top["healthy"],
        "advice": label_catalog.advice_for(top["label"]),
        "results": results,
        "model_file": adapter.filename,
        "model_kind": adapter.kind,
        "image": metadata,
        "crop_hint": crop_hint or "",
        # Nothing matched with confidence -> say so instead of inventing a disease.
        "needs_review": top["confidence"] < MIN_CONFIDENCE_HINT,
        "confidence_note": (
            "" if top["confidence"] >= MIN_CONFIDENCE_HINT else
            f"Top confidence is below {MIN_CONFIDENCE_HINT:.0%}; treat this as a hint and "
            "confirm with your local agriculture officer or a lab."
        ),
        "catalog": label_catalog.validate_label_set(list(label_ids)),
        "raw_labels": raw_labels,
    }
