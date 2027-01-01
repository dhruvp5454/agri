# Crop recommendation training dataset

The shipped model is trained on the **real public `Crop_recommendation` dataset**, bundled
at `data/Crop_recommendation.csv`. A second, deterministically generated CSV exists only as
an offline fallback and is never used unless you ask for it explicitly.

| | Primary (default) | Fallback (opt-in) |
|---|---|---|
| File | `data/Crop_recommendation.csv` | `data/crops.csv` |
| Origin | public Kaggle *Crop Recommendation* dataset | `dataset.py` generator, `seed = 42` |
| Rows | **2,200** (100 per crop) | 2,992 (136 per crop) |
| Nature | laboratory soil/climate readings | **synthetic - NOT field-measured** |
| Selected by | default | `--regenerate-dataset` |

`model_meta.json` records which file produced the deployed artifacts under
`dataset_file` / `dataset_provenance`, so there is never any doubt about lineage.

---

## 1. Primary dataset - public Kaggle `Crop_recommendation.csv`

- **File:** `ai_engine/crop_recommendation/data/Crop_recommendation.csv`
- **Columns:** `N,P,K,temperature,humidity,ph,rainfall,label` (case-sensitive; the trainer
  fails loudly listing any missing column)
- **Size:** 2,200 rows, **100 rows per crop**, 22 crops (balanced)
- **Features:** N, P, K (kg/ha), temperature (C), humidity (%), pH, rainfall (mm)
- **Crops (22), names kept verbatim:**
  `apple, banana, blackgram, chickpea, coconut, coffee, cotton, grapes, jute, kidneybeans,
  lentil, maize, mango, mothbeans, mungbean, muskmelon, orange, papaya, pigeonpeas,
  pomegranate, rice, watermelon`

> **Licence note.** Before redistributing this CSV outside your own team, confirm the terms
> on the dataset's Kaggle page. The file here is a bundled training fixture, not a
> government data source, and no row corresponds to a plot you can visit.

### Supported crops changed in `crop-rf-2.0.0`

The previous synthetic set used aliases (`chapati`, `moth`, `noddy`, `ghee`, `musk mango`)
and four crops that are **not** in the Kaggle file (`tobacco`, `tomato`, `potato`,
`sweet potato`). The real dataset instead contains `blackgram`, `grapes`, `lentil` and
`pomegranate`. So the deployed model supports exactly the 22 crops listed above -
`potato` and `tomato` are **not** predictable crops under this model. Add region-specific
rows (and retrain) if you need them; the API reports whatever class list the artifacts
carry, and never invents a crop outside it.

---

## 2. Fallback dataset - deterministic synthetic generator

**Synthetic and clearly labelled as such.** Use it only when a real CSV is unavailable:
`python manage.py train_crop_model --regenerate-dataset`. The trainer never falls back to
it implicitly - `ensure_dataset()` raises if the requested CSV is missing.

- **File:** `data/crops.csv` - **2,992 rows** = 22 crops x 136 rows
- **Generator:** `dataset.py` (`seed = 42`, byte-for-byte reproducible)

### Generation rules

1. **Crops (22)** - the generator's own parameter set, names including its odd
   transliterations: `rice, maize, chapati, moth, noddy, coffee, ghee, banana, watermelon,
   muskmelon, apple, musk mango, orange, papaya, coconut, cotton, jute, tobacco,
   green gram, tomato, potato, sweet potato`.
   (`chapati` = chickpea, `moth` = mothbeans, `noddy` = kidneybeans, `ghee` = pigeonpeas,
   `musk mango` = mango.)
2. **Per-crop agronomic window** `(min, max)` for each of the 7 features, compiled from the
   label-conditioned parameter windows of the public Crop/Recommendation dataset and from
   standard Indian fertilizer + moisture ranges (see the table below).
3. **Drawing a value** - `random.gauss(centre, window_width / 4)` where
   `centre = (min + max) / 2`, then clipped to `[min, max]` and finally clamped to the
   global envelope. Most samples sit near the crop's optimum while neighbouring windows
   still overlap, so the problem is learnable but not trivially separable.
4. **Rounding** mimics recorded readings: 1 decimal for `N/P/K/rainfall`, 2 decimals for
   `temperature/humidity/ph`.
5. **Order** - crops are emitted in `dataset.CROPS` order, features in
   `FEATURE_ORDER = [N, P, K, temperature, humidity, ph, rainfall]`. Deterministic given
   the seed.

### Global envelope (the generator never exceeds it)

| Feature | Documented range | Observed min | Observed max | Anchored by |
|---|---|---|---|---|
| N (kg/ha) | 0 - 140 | 0.0 | 140.0 | `moth` (legume, low N) / `potato`, `tobacco` |
| P (kg/ha) | 5 - 145 | 5.0 | 145.0 | `jute` / `apple` |
| K (kg/ha) | 5 - 205 | 5.0 | 205.0 | `ghee` / `moth` (high-K desert plots) |
| temperature (C) | 8 - 48 | 8.0 | 48.0 | `apple` / `moth` |
| humidity (%) | 14 - 100 | 14.0 | 100.0 | `moth` / `coffee` |
| pH | 3.5 - 10 | 3.5 | 10.0 | `rice` (acid sulphate plots) / `moth` |
| rainfall (mm) | 20 - 300 | 20.0 | 300.0 | `moth` / `rice` |

### Per-crop windows used by the generator

| Crop | N | P | K | Temp (C) | Humidity (%) | pH | Rainfall (mm) |
|---|---|---|---|---|---|---|---|
| rice | 30-60 | 35-60 | 35-60 | 18-32 | 72-96 | 3.5-6.8 | 150-300 |
| maize | 55-100 | 30-55 | 30-55 | 18-30 | 62-88 | 5.5-7.6 | 50-120 |
| chapati (chickpea) | 35-60 | 55-80 | 75-100 | 15-30 | 74-92 | 6.8-9.0 | 60-100 |
| moth (mothbeans) | 0-45 | 45-70 | 150-205 | 24-48 | 14-62 | 6.5-10.0 | 20-90 |
| noddy (kidneybeans) | 15-35 | 35-55 | 30-55 | 15-28 | 65-90 | 5.2-7.2 | 60-130 |
| coffee | 90-120 | 15-30 | 20-40 | 18-28 | 85-100 | 5.0-7.0 | 140-230 |
| ghee (pigeonpeas) | 15-40 | 50-75 | 5-35 | 23-36 | 55-82 | 5.8-7.6 | 55-120 |
| banana | 75-105 | 70-90 | 40-60 | 23-30 | 75-88 | 5.2-7.0 | 90-150 |
| watermelon | 75-105 | 42-62 | 42-62 | 23-32 | 78-94 | 5.6-7.4 | 110-180 |
| muskmelon | 85-115 | 52-72 | 42-62 | 23-34 | 86-98 | 5.8-7.4 | 80-130 |
| apple | 15-35 | 118-145 | 18-38 | 8-25 | 88-98 | 5.2-7.0 | 80-140 |
| musk mango | 10-30 | 18-38 | 38-58 | 26-42 | 42-68 | 5.2-7.6 | 70-130 |
| orange | 48-72 | 8-22 | 38-58 | 20-30 | 88-98 | 5.8-7.6 | 90-140 |
| papaya | 45-68 | 45-62 | 45-62 | 28-38 | 88-98 | 5.8-7.2 | 115-160 |
| coconut | 12-26 | 12-26 | 22-42 | 23-32 | 86-98 | 5.4-7.0 | 190-240 |
| cotton | 98-128 | 6-20 | 12-28 | 18-32 | 72-88 | 6.2-8.6 | 65-105 |
| jute | 72-95 | 5-18 | 28-45 | 18-28 | 74-92 | 5.8-7.4 | 150-200 |
| tobacco | 105-128 | 8-22 | 22-42 | 18-32 | 62-82 | 5.2-7.2 | 110-155 |
| green gram | 15-40 | 58-78 | 12-28 | 25-36 | 58-75 | 6.0-7.6 | 55-95 |
| tomato | 78-100 | 98-120 | 40-60 | 18-30 | 84-96 | 5.6-7.2 | 90-130 |
| potato | 105-140 | 42-60 | 50-72 | 12-24 | 82-96 | 4.6-6.6 | 65-115 |
| sweet potato | 25-45 | 42-60 | 42-60 | 22-32 | 84-96 | 4.8-6.6 | 100-140 |

---

## 3. Current model quality

Trained with `RandomForestClassifier(n_estimators=150, min_samples_leaf=5,
max_features="sqrt")` on a stratified 80/20 split (`random_state=42`):

| Model | Dataset | Held-out accuracy | Held-out rows |
|---|---|---|---|
| `crop-rf-2.0.0` | real Kaggle CSV | **0.9932** | 440 |
| `crop-rf-1.0.0` | synthetic fallback | 0.9800 | 599 |

Every crop in the 2.0.0 run scores F1 >= 0.97. See `artifacts/model_meta.json` for the exact
numbers of the last run. The casual synthetic accuracy is the reason the synthetic CSV is
no longer the default: a generator can be tuned until the score is high, which proves the
pipeline works but tells you nothing about real soil.

`min_samples_leaf=5` is deliberate: unpruned trees saturate `predict_proba` at exactly
1.0 for prototypical inputs, which would make the API's "top 3" meaningless
(1.000 / 0.000 / 0.000). Averaging over at least 5 training samples per leaf costs
~0.7 percentage points of accuracy and gives usable runner-up probabilities on
in-between soils (e.g. 0.44 / 0.12 / 0.10).

---

## 4. Retraining and swapping datasets

```bash
# real dataset (default)
python manage.py train_crop_model

# synthetic fallback, written to data/crops.csv (never overwrites the real CSV)
python manage.py train_crop_model --regenerate-dataset

# any other CSV with the same header
python manage.py train_crop_model --dataset path/to/your.csv
```

Checklist when you change the training data:

1. Header must be exactly `N,P,K,temperature,humidity,ph,rainfall,label`.
   `train.load_dataset()` fails loudly listing any missing column.
2. Re-train: artifacts are overwritten and `model_meta.json` records `dataset_file`, the
   class list and the accuracy, so you can confirm which dataset produced the deployed model.
3. Nothing else needs editing: `predictor.py` validates feature names/order/ranges and reads
   the class list from the artifacts, so new/renamed labels are picked up automatically
   (out-of-range inputs still get rejected with HTTP 400).
4. **Bump `MODEL_VERSION` in `train.py`** whenever the training data or algorithm changes -
   the version is stored on every `CropRecommendation` history row and returned by the API,
   so farmers can see which model answered them.

Do not describe the Kaggle-sourced model as field-validated for a specific region in
farmer-facing copy; it is a decision-support hint, and the API response keeps the top-3
alternatives visible rather than pretending a single answer.