"""Disease-detection service layer.

Single entry point used by the API: validate the uploaded bytes, run the installed
classifier, persist an honest history row. Every failure path stores what happened
(`status`) and answers with the correct HTTP code - nothing is ever reported as a
diagnosis unless a real model produced it.
"""
from __future__ import annotations

from decimal import Decimal

from ai_engine.disease_detection import preprocessor, predictor
from core.exceptions import ServiceUnavailableError
from disease_detection.models import Prediction


class UnusableImageError(Exception):
    """A file that *looks* like an image but cannot be decoded (row saved: invalid_image)."""

    def __init__(self, message: str, record: Prediction | None = None):
        super().__init__(message)
        self.message = message
        self.record = record


class DiseaseModelMissingError(ServiceUnavailableError):
    """No installed classifier (row saved: model_unavailable)."""

    default_code = "service_unavailable"


def _save_record(farmer, upload, crop_hint: str, *, status: str, disease_name: str = "",
                 confidence=None, raw_result: dict | None = None) -> Prediction:
    upload.seek(0)
    return Prediction.objects.create(
        farmer=farmer,
        image=upload,
        crop_hint=crop_hint or "",
        disease_name=disease_name or "",
        confidence=confidence,
        raw_result=raw_result or {},
        status=status,
    )


def analyse(farmer, upload, crop_hint: str = "", top_n: int = predictor.TOP_N) -> tuple[Prediction, dict]:
    """Validate + classify one upload, persisting the attempt.

    Raises:
        ImageValidationError      - not an image at all / over the size limit -> 400, no row.
        UnusableImageError        - image-shaped but undecodable -> 400, row status=invalid_image.
        DiseaseModelMissingError  - nothing installed / broken artifact -> 503,
                                    row status=model_unavailable.
    """
    content = bytes(upload.read())
    upload.seek(0)

    # 1. byte-level checks. A renamed text file is rejected without storing it.
    preprocessor.check_size(content)
    if preprocessor.sniff_format(content) is None:
        raise preprocessor.ImageValidationError(
            "This is not a JPG, PNG or WEBP image, so it cannot be analysed."
        )

    # 2. real decode check (truncated/corrupt files still produce an audit row).
    try:
        preprocessor.verify_image(content, filename=getattr(upload, "name", None))
    except preprocessor.ImageValidationError as exc:
        record = _save_record(
            farmer, upload, crop_hint, status=Prediction.Status.INVALID_IMAGE,
            raw_result={"error": str(exc), "stage": "verify_image"},
        )
        raise UnusableImageError(str(exc), record=record) from exc

    # 3. classifier. Absent artifact -> honest 503, never a guessed disease.
    if not predictor.model_available():
        record = _save_record(
            farmer, upload, crop_hint, status=Prediction.Status.MODEL_UNAVAILABLE,
            raw_result={"model_dir": str(predictor.get_model_dir()),
                        "looked_for": [predictor.PT_FILENAME, predictor.JOBLIB_FILENAME,
                                       predictor.H5_FILENAME],
                        "docs": predictor.INSTALL_DOC},
        )
        raise DiseaseModelMissingError(predictor.NO_MODEL_MESSAGE)

    outcome = predictor.predict(
        content, filename=getattr(upload, "name", None), crop_hint=crop_hint, top_n=top_n
    )
    record = _save_record(
        farmer, upload, crop_hint,
        status=Prediction.Status.OK,
        disease_name=outcome["disease_name"],
        confidence=Decimal(str(outcome["confidence"])),
        raw_result=outcome,
    )
    return record, outcome
