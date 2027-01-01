"""AgriSathi AI engine.

Plain-python package holding the model code, generated datasets and artifacts for
the feature apps (`recommendations`, `disease_detection`, `assistant`).

This package is deliberately NOT a Django app: it holds no models or views.
Django apps import the services exposed here. Importing this package pulls in no
heavy dependency (scikit-learn / joblib / Pillow are imported lazily by the
submodules that need them), so it stays cheap to import from anywhere.

Artifact locations are configured in `config/settings.py`:
    CROP_MODEL_DIR    = ai_engine/crop_recommendation/artifacts
    DISEASE_MODEL_DIR = ai_engine/disease_detection/artifacts
"""

__all__ = ["crop_recommendation", "disease_detection", "assistant"]
