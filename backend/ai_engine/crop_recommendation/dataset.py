"""Training-set source for the crop recommender.

TWO DATASETS, ONE DEFAULT
-------------------------
`DATA_FILE` (the default the trainers use) is the **public Kaggle
`Crop_recommendation` CSV** shipped next to this file as
`data/Crop_recommendation.csv` - 2200 rows of laboratory soil and climate
readings across 22 crops. That is the dataset the shipped artifacts are trained
on, and `model_meta.json` records it as the provenance.

`SYNTHETIC_DATA_FILE` (`data/crops.csv`) is an optional, fully seeded generator
used only as an offline fallback when a real CSV is unavailable. Its rows are
NOT field-measured observations and the trainers never fall back to it
implicitly - you must pass `--regenerate-dataset` explicitly. See `DATASET.md`.

MODEL
-----
For every crop the synthetic generator defines an agronomic parameter window
(min, max) per feature, taken from the label-conditioned parameter windows of the
public `Crop_recommendation` dataset and from standard Indian fertilizer/moisture
recommendation ranges. Each row is drawn from a Gaussian centred on the middle of
the window with sigma = window_width / 4, then clipped to the window. That keeps
most samples near the crop optimum while letting neighbouring windows overlap -
so the task stays learnable but is not trivially separable.

Everything is seeded (`SEED = 42`), so the synthetic CSV is byte-for-byte
reproducible.
"""
from __future__ import annotations

import csv
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

MODULE_DIR = Path(__file__).resolve().parent

#: Default training set: the real, documented public dataset (see DATASET.md).
DATA_FILE = MODULE_DIR / "data" / "Crop_recommendation.csv"
#: Optional offline fallback generated deterministically (never used implicitly).
SYNTHETIC_DATA_FILE = MODULE_DIR / "data" / "crops.csv"

#: Provenance recorded in `model_meta.json` and surfaced by the API.
REAL_DATASET_PROVENANCE = (
    "public Kaggle 'Crop Recommendation' dataset (Crop_recommendation.csv), "
    "2200 lab soil/climate readings across 22 crops"
)
SYNTHETIC_DATASET_PROVENANCE = "synthetic generator (ai_engine/crop_recommendation/dataset.py)"


def provenance_for(path: Path | str) -> str:
    """Honest provenance string for whichever dataset file is being trained on."""
    name = Path(path).name.lower()
    if name == SYNTHETIC_DATA_FILE.name.lower():
        return SYNTHETIC_DATASET_PROVENANCE
    if name == DATA_FILE.name.lower():
        return REAL_DATASET_PROVENANCE
    return f"external CSV supplied at training time ({Path(path).name})"

#: Canonical feature order. Trainers, predictors and the API all agree on this.
FEATURE_ORDER: list[str] = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]

#: Human-readable units, used in docs and error messages only.
FEATURE_UNITS: dict[str, str] = {
    "N": "kg/ha (nitrogen)",
    "P": "kg/ha (phosphorus)",
    "K": "kg/ha (potassium)",
    "temperature": "C",
    "humidity": "%",
    "ph": "pH (1:1 soil slurry)",
    "rainfall": "mm",
}

#: Global parameter envelope the generator stays inside (documented in DATASET.md).
FEATURE_ENVELOPE: dict[str, tuple[float, float]] = {
    "N": (0.0, 140.0),
    "P": (5.0, 145.0),
    "K": (5.0, 205.0),
    "temperature": (8.0, 48.0),
    "humidity": (14.0, 100.0),
    "ph": (3.5, 10.0),
    "rainfall": (20.0, 300.0),
}

SEED = 42
ROWS_PER_CROP = 136  # 22 crops * 136 = 2992 rows (~3000)


@dataclass(frozen=True)
class CropWindow:
    """Inclusive (min, max) agronomic window per feature for one crop."""

    crop: str
    N: tuple[float, float]
    P: tuple[float, float]
    K: tuple[float, float]
    temperature: tuple[float, float]
    humidity: tuple[float, float]
    ph: tuple[float, float]
    rainfall: tuple[float, float]

    def window(self, feature: str) -> tuple[float, float]:
        return getattr(self, feature)


# The 22 standard crops of the public Crop_Recommendation parameter set.
# Names are kept verbatim (including the source dataset's odd transliterations:
# chapati = chickpea, moth = mothbeans, noddy = kidneybeans, ghee = pigeonpeas,
# musk mango = mango) so a Kaggle CSV drops straight in without relabelling.
CROPS: list[CropWindow] = [
    CropWindow("rice", N=(30, 60), P=(35, 60), K=(35, 60), temperature=(18, 32),
               humidity=(72, 96), ph=(3.5, 6.8), rainfall=(150, 300)),
    CropWindow("maize", N=(55, 100), P=(30, 55), K=(30, 55), temperature=(18, 30),
               humidity=(62, 88), ph=(5.5, 7.6), rainfall=(50, 120)),
    CropWindow("chapati", N=(35, 60), P=(55, 80), K=(75, 100), temperature=(15, 30),
               humidity=(74, 92), ph=(6.8, 9.0), rainfall=(60, 100)),
    CropWindow("moth", N=(0, 45), P=(45, 70), K=(150, 205), temperature=(24, 48),
               humidity=(14, 62), ph=(6.5, 10.0), rainfall=(20, 90)),
    CropWindow("noddy", N=(15, 35), P=(35, 55), K=(30, 55), temperature=(15, 28),
               humidity=(65, 90), ph=(5.2, 7.2), rainfall=(60, 130)),
    CropWindow("coffee", N=(90, 120), P=(15, 30), K=(20, 40), temperature=(18, 28),
               humidity=(85, 100), ph=(5.0, 7.0), rainfall=(140, 230)),
    CropWindow("ghee", N=(15, 40), P=(50, 75), K=(5, 35), temperature=(23, 36),
               humidity=(55, 82), ph=(5.8, 7.6), rainfall=(55, 120)),
    CropWindow("banana", N=(75, 105), P=(70, 90), K=(40, 60), temperature=(23, 30),
               humidity=(75, 88), ph=(5.2, 7.0), rainfall=(90, 150)),
    CropWindow("watermelon", N=(75, 105), P=(42, 62), K=(42, 62), temperature=(23, 32),
               humidity=(78, 94), ph=(5.6, 7.4), rainfall=(110, 180)),
    CropWindow("muskmelon", N=(85, 115), P=(52, 72), K=(42, 62), temperature=(23, 34),
               humidity=(86, 98), ph=(5.8, 7.4), rainfall=(80, 130)),
    CropWindow("apple", N=(15, 35), P=(118, 145), K=(18, 38), temperature=(8, 25),
               humidity=(88, 98), ph=(5.2, 7.0), rainfall=(80, 140)),
    CropWindow("musk mango", N=(10, 30), P=(18, 38), K=(38, 58), temperature=(26, 42),
               humidity=(42, 68), ph=(5.2, 7.6), rainfall=(70, 130)),
    CropWindow("orange", N=(48, 72), P=(8, 22), K=(38, 58), temperature=(20, 30),
               humidity=(88, 98), ph=(5.8, 7.6), rainfall=(90, 140)),
    CropWindow("papaya", N=(45, 68), P=(45, 62), K=(45, 62), temperature=(28, 38),
               humidity=(88, 98), ph=(5.8, 7.2), rainfall=(115, 160)),
    CropWindow("coconut", N=(12, 26), P=(12, 26), K=(22, 42), temperature=(23, 32),
               humidity=(86, 98), ph=(5.4, 7.0), rainfall=(190, 240)),
    CropWindow("cotton", N=(98, 128), P=(6, 20), K=(12, 28), temperature=(18, 32),
               humidity=(72, 88), ph=(6.2, 8.6), rainfall=(65, 105)),
    CropWindow("jute", N=(72, 95), P=(5, 18), K=(28, 45), temperature=(18, 28),
               humidity=(74, 92), ph=(5.8, 7.4), rainfall=(150, 200)),
    CropWindow("tobacco", N=(105, 128), P=(8, 22), K=(22, 42), temperature=(18, 32),
               humidity=(62, 82), ph=(5.2, 7.2), rainfall=(110, 155)),
    CropWindow("green gram", N=(15, 40), P=(58, 78), K=(12, 28), temperature=(25, 36),
               humidity=(58, 75), ph=(6.0, 7.6), rainfall=(55, 95)),
    CropWindow("tomato", N=(78, 100), P=(98, 120), K=(40, 60), temperature=(18, 30),
               humidity=(84, 96), ph=(5.6, 7.2), rainfall=(90, 130)),
    CropWindow("potato", N=(105, 140), P=(42, 60), K=(50, 72), temperature=(12, 24),
               humidity=(82, 96), ph=(4.6, 6.6), rainfall=(65, 115)),
    CropWindow("sweet potato", N=(25, 45), P=(42, 60), K=(42, 60), temperature=(22, 32),
               humidity=(84, 96), ph=(4.8, 6.6), rainfall=(100, 140)),
]

CROP_NAMES: list[str] = [c.crop for c in CROPS]

# Decimal places per feature, mimicking how lab/field readings are recorded.
_PRECISION: dict[str, int] = {
    "N": 1, "P": 1, "K": 1, "rainfall": 1, "temperature": 2, "humidity": 2, "ph": 2,
}


def _draw(rng: random.Random, lo: float, hi: float) -> float:
    """Gaussian draw centred on the window, clipped to it, envelope-safe."""
    lo, hi = max(lo, -1e9), min(hi, 1e9)
    centre = (lo + hi) / 2.0
    sigma = max((hi - lo) / 4.0, 1e-6)
    value = rng.gauss(centre, sigma)
    return min(max(value, lo), hi)


def build_rows(
    crops: Iterable[CropWindow] = None,
    rows_per_crop: int = ROWS_PER_CROP,
    seed: int = SEED,
) -> list[dict]:
    """Return the generated rows (list of dicts) in a stable, reproducible order."""
    crops = list(crops if crops is not None else CROPS)
    rng = random.Random(seed)
    rows: list[dict] = []
    for crop in crops:
        for _ in range(rows_per_crop):
            row: dict = {}
            for feature in FEATURE_ORDER:
                lo, hi = crop.window(feature)
                # Never exceed the documented global envelope.
                glo, ghi = FEATURE_ENVELOPE[feature]
                lo, hi = max(lo, glo), min(hi, ghi)
                row[feature] = round(_draw(rng, lo, hi), _PRECISION[feature])
            row["label"] = crop.crop
            rows.append(row)
    return rows


def write_dataset(rows: list[dict], path: Path = SYNTHETIC_DATA_FILE) -> Path:
    """Write rows to `path` as CSV with columns N,P,K,temperature,humidity,ph,rainfall,label."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = FEATURE_ORDER + ["label"]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path


def generate(path: Path = SYNTHETIC_DATA_FILE, rows_per_crop: int = ROWS_PER_CROP,
             seed: int = SEED) -> Path:
    """Generate and persist the synthetic CSV; returns the written path.

    Defaults to `SYNTHETIC_DATA_FILE` (`data/crops.csv`) so it can never overwrite
    the real `data/Crop_recommendation.csv`.
    """
    return write_dataset(build_rows(rows_per_crop=rows_per_crop, seed=seed), path)


if __name__ == "__main__":  # `python ai_engine/crop_recommendation/dataset.py`
    out = generate()
    print(f"Wrote {ROWS_PER_CROP * len(CROPS)} rows across {len(CROPS)} crops to {out}")
