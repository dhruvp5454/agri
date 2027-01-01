"""Plant disease detection model code.

Submodules (imported explicitly, nothing re-exported eagerly):

    labels.py        the 38 PlantVillage-style classes the model can predict
    preprocessor.py  Pillow validation + 224x224 RGB normalisation
    predictor.py     artifact discovery/loading adapters (never invents a result)

`install_model.md` documents how to train and place a real classifier.
The feature is honest-by-design: with no model installed it reports
"unavailable" (HTTP 503) instead of returning a fabricated disease.
"""

__all__ = ["labels", "preprocessor", "predictor"]
