"""Crop recommendation model pipeline.

Submodules (import them explicitly - nothing is re-exported eagerly so that the
training script stays dependency-light and runnable outside Django):

    dataset.py    training-set source: the real public `Crop_recommendation.csv`
                  by default, plus an optional seeded synthetic fallback
    train.py      RandomForest trainer; runnable as a plain script and through
                  `python manage.py train_crop_model`
    predictor.py  artifact-loading inference service used by the API layer
                  (needs Django settings, so it is only imported by Django code)

See `DATASET.md` for the dataset provenance and the synthetic fallback rules.
"""

__all__ = ["dataset", "predictor", "train"]
