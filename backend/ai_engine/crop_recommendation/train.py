"""Train the AgriSathi crop recommender (RandomForest over the 7 soil/climate features).

Two ways to run it - both write identical artifacts:

    # 1. plain script, no Django required
    python ai_engine/crop_recommendation/train.py [--regenerate-dataset] [--rows-per-crop 136]

    # 2. through Django (same code, prints where the API will look for artifacts)
    python manage.py train_crop_model

Artifacts written to `artifacts/` next to this file (== `settings.CROP_MODEL_DIR`):
    crop_model.joblib      RandomForestClassifier
    label_encoder.joblib   LabelEncoder over the crop names
    model_meta.json        accuracy, trained_at, feature order, class list, version
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent
BACKEND_ROOT = MODULE_DIR.parent.parent
for _bootstrap in (str(BACKEND_ROOT), str(MODULE_DIR)):
    if _bootstrap not in sys.path:
        sys.path.insert(0, _bootstrap)

import joblib  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.metrics import accuracy_score, classification_report  # noqa: E402
from sklearn.model_selection import train_test_split  # noqa: E402
from sklearn.preprocessing import LabelEncoder  # noqa: E402

from ai_engine.crop_recommendation import dataset as dataset_module  # noqa: E402

DATA_FILE = dataset_module.DATA_FILE
ARTIFACTS_DIR = MODULE_DIR / "artifacts"
MODEL_FILE = "crop_model.joblib"
LABEL_ENCODER_FILE = "label_encoder.joblib"
META_FILE = "model_meta.json"

FEATURE_ORDER = dataset_module.FEATURE_ORDER  # N,P,K,temperature,humidity,ph,rainfall
MODEL_VERSION = "crop-rf-2.0.0"
N_ESTIMATORS = 150
#: Leaves must hold at least this many samples. Full-depth trees make the forest
#: saturate at predict_proba == 1.0 for every input, which would give the API a
#: meaningless "top-3" (1.0 / 0.0 / 0.0). Averaging over >=5 samples per leaf keeps
#: held-out accuracy at essentially the same level and produces usable runner-up
#: probabilities for the farmer.
MIN_SAMPLES_LEAF = 5
TEST_SIZE = 0.2
RANDOM_STATE = dataset_module.SEED


def ensure_dataset(path: Path = DATA_FILE, regenerate: bool = False,
                   rows_per_crop: int = dataset_module.ROWS_PER_CROP,
                   seed: int = dataset_module.SEED) -> Path:
    """Resolve the CSV to train on.

    With `regenerate` the deterministic synthetic fallback is written to
    `SYNTHETIC_DATA_FILE` and returned - never to the real `DATA_FILE`. Otherwise the
    requested file must already exist: AgriSathi trains on a real, documented dataset
    and never silently substitutes generated rows for it.
    """
    if regenerate:
        out = dataset_module.SYNTHETIC_DATA_FILE
        dataset_module.generate(out, rows_per_crop=rows_per_crop, seed=seed)
        return out
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Training dataset not found: {path}\n"
            f"AgriSathi trains on the real public dataset shipped as "
            f"data/{dataset_module.DATA_FILE.name} (see DATASET.md). To use the "
            f"deterministic synthetic fallback instead, pass --regenerate-dataset."
        )
    return path


def load_dataset(path: Path = DATA_FILE) -> pd.DataFrame:
    frame = pd.read_csv(path)
    missing = [c for c in FEATURE_ORDER + ["label"] if c not in frame.columns]
    if missing:
        raise ValueError(f"{path} is missing required column(s): {', '.join(missing)}")
    return frame


def train_model(
    path: Path = DATA_FILE,
    out_dir: Path = ARTIFACTS_DIR,
    regenerate_dataset: bool = False,
    rows_per_crop: int = dataset_module.ROWS_PER_CROP,
    seed: int = dataset_module.SEED,
    n_estimators: int = N_ESTIMATORS,
    min_samples_leaf: int = MIN_SAMPLES_LEAF,
    verbose: bool = True,
) -> dict:
    """Stratified 80/20 split, RandomForest(n_estimators=150), persist artifacts."""
    path = ensure_dataset(path, regenerate=regenerate_dataset, rows_per_crop=rows_per_crop, seed=seed)
    frame = load_dataset(path)

    X = frame[FEATURE_ORDER].to_numpy(dtype="float64")
    y = frame["label"].astype(str).to_numpy()

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=seed, stratify=y
    )

    model = RandomForestClassifier(
        n_estimators=n_estimators,
        min_samples_leaf=min_samples_leaf,
        max_features="sqrt",
        random_state=seed,
        n_jobs=-1,
        class_weight=None,
    )
    model.fit(X_train, y_train)
    predictions = model.predict(X_test)
    accuracy = float(accuracy_score(y_test, predictions))

    encoder = LabelEncoder().fit(y)  # fitted on ALL classes so predict_proba covers every crop
    labels = [str(label) for label in encoder.classes_]

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, out_dir / MODEL_FILE)
    joblib.dump(encoder, out_dir / LABEL_ENCODER_FILE)

    meta = {
        "model_version": MODEL_VERSION,
        "algorithm": "RandomForestClassifier",
        "n_estimators": int(n_estimators),
        "min_samples_leaf": int(min_samples_leaf),
        "accuracy": round(accuracy, 6),
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "feature_order": list(FEATURE_ORDER),
        "classes": labels,
        "n_classes": len(labels),
        "n_samples": int(len(frame)),
        "train_size": int(len(X_train)),
        "test_size": int(len(X_test)),
        "test_size_ratio": TEST_SIZE,
        "random_state": int(seed),
        "sklearn_version": _sklearn_version(),
        "dataset_file": Path(path).name,
        # Honest provenance for whichever dataset file was actually trained on.
        "dataset_provenance": dataset_module.provenance_for(path),
    }
    (out_dir / META_FILE).write_text(json.dumps(meta, indent=2), encoding="utf-8")

    if verbose:
        print(f"Dataset: {path} ({len(frame)} rows, {len(labels)} classes)")
        print(f"Split: stratified 80/20 -> train={len(X_train)} test={len(X_test)}")
        print(f"\n{classification_report(y_test, predictions, zero_division=0)}")
        print(f"Accuracy: {accuracy:.4f}")
        print(f"Artifacts written to: {out_dir}")
        for name in (MODEL_FILE, LABEL_ENCODER_FILE, META_FILE):
            print(f"  - {out_dir / name}")
    return meta


def _sklearn_version() -> str:
    import sklearn

    return sklearn.__version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train the AgriSathi crop recommendation model.")
    parser.add_argument("--dataset", default=str(DATA_FILE), help="Path to the training CSV.")
    parser.add_argument("--out-dir", default=str(ARTIFACTS_DIR), help="Artifact output directory.")
    parser.add_argument("--regenerate-dataset", action="store_true",
                        help="Rebuild the synthetic CSV from the generator before training.")
    parser.add_argument("--rows-per-crop", type=int, default=dataset_module.ROWS_PER_CROP)
    parser.add_argument("--seed", type=int, default=dataset_module.SEED)
    parser.add_argument("--n-estimators", type=int, default=N_ESTIMATORS)
    parser.add_argument("--min-samples-leaf", type=int, default=MIN_SAMPLES_LEAF,
                        help="Raise for softer probabilities, lower for sharper ones.")
    parser.add_argument("--quiet", action="store_true", help="Only print the accuracy line.")
    args = parser.parse_args(argv)

    meta = train_model(
        path=Path(args.dataset),
        out_dir=Path(args.out_dir),
        regenerate_dataset=args.regenerate_dataset,
        rows_per_crop=args.rows_per_crop,
        seed=args.seed,
        n_estimators=args.n_estimators,
        min_samples_leaf=args.min_samples_leaf,
        verbose=not args.quiet,
    )
    if args.quiet:
        print(f"accuracy={meta['accuracy']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
