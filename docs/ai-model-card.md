# AgriSathi AI model card

Covers the three model-backed services. Every number here is copied from an artifact
metadata file produced by an actual training run in this repository, or from the code that
serves it. Where a number does not exist, this card says so instead of inventing one.

| Service | Real artifact? | Serving behaviour when unavailable |
|---|---|---|
| Crop recommendation | Yes — `crop_model.joblib` + `label_encoder.joblib` + `model_meta.json` | Raises `CropModelUnavailable`; instructs `python manage.py train_crop_model`. No guessed crop. |
| Plant disease detection | Yes — `disease_model.pt` (TorchScript) + `disease_model_meta.json` | HTTP **503**, history row `status="model_unavailable"`. No guessed disease. |
| Multilingual assistant | No trained model — a language model API plus a curated knowledge base | Tagged `mode="fallback"`, with the reason stated to the user. |

---

## 1. Crop recommendation

**Model:** `RandomForestClassifier`, 150 trees, `min_samples_leaf = 5`, `random_state = 42`,
scikit-learn 1.9.1. Version `crop-rf-2.0.0`, trained 2026-10-25T00:49:01Z.

**Task:** 22-way classification of a suitable crop from seven soil/climate inputs.

**Inputs (exact feature order, validated before inference):** `N`, `P`, `K`, `temperature`,
`humidity`, `ph`, `rainfall`.

**Output:** top-N ranked crops, each with the model's **real predicted softmax probability**
reported as `confidence` (4 dp) — `predictor.predict_top()` calls `predict_proba`, so these
are genuine class probabilities, not a rescaled score.

**Training data:** the public Kaggle *Crop Recommendation* dataset, bundled at
`ai_engine/crop_recommendation/data/Crop_recommendation.csv`. 2,200 rows, 100 per crop, 22
crops, laboratory-style soil/climate readings. `model_meta.json` records
`dataset_file` / `dataset_provenance`, so lineage is auditable. A second file,
`data/crops.csv`, is a deterministic synthetic generator used **only** if
`--regenerate-dataset` is passed deliberately; the shipped model was not trained on it.

**Split and reported metric:** 1,760 train / 440 test (80/20, seeded). Reported
**accuracy 0.993182** on that held-out split.

### Limitations a reviewer must see

- The dataset is balanced and clean by construction; near-perfect accuracy on it is
  expected and **is not evidence of field performance**. It says the model learned this
  table, not Gujarat's soils.
- No Gujarat-specific validation exists: no district stratification, no kharif/rabi season
  split, no independent evaluation by an agronomist.
- The label set is crop *name* only — no variety, no sowing window, no yield or market
  expectation, no irrigation requirement, no input cost.
- Cropland suitability depends on things the model never sees: rainfall pattern in the
  season, previous crop, pest pressure, seed availability, water entitlement, farmer skill
  and price expectations.
- The 80/20 split is random over a dataset with 100 near-identical rows per class, so
  rows from the same generating cluster can land on both sides. Treat 0.993 as an
  in-distribution figure and nothing more.

### Intended use

A **shortlist generator** inside the farmer's decision, shown beside their own soil-test
records. Not a recommendation to buy seed for, and not advice a department should issue
without an agriculture officer's approval. The UI presents ranked options with confidence,
and the expert-consultation path exists for the farmer to escalate.

### Required before a pilot claims value

1. Independent evaluation on real Gujarat field records (with an officer-supplied dataset),
   reported as top-1 and top-3 hit rate against what farmers actually succeeded with.
2. A confidence threshold with an explicit "ask an expert" branch when the top probability
   is weak or the top two are close.
3. A dataset-provenance note in the proposal naming licence and usage rights.
4. Retraining pipeline reproducibility test (same seed → same metrics).

---

## 2. Plant disease detection

**Model:** `mobilenet_v3_small` with frozen ImageNet `IMAGENET1K_V1` weights, 576-dim
embedding, `nn.Linear` head trained on cached backbone features, exported as TorchScript.
Framework torch 2.14.1+cpu, trained 2026-10-25T00:35:45Z, seed 1337.

**Task:** 38-way classification of leaf photos (crops include apple, blueberry, cherry,
corn, grape, orange, peach, bell pepper, potato, raspberry, soybean, squash, strawberry,
tomato — see `disease_model_meta.json.labels` for the authoritative list).

**Input contract:** 224×224 RGB, rescaled 0–1 (the adapter divides by 255), ImageNet
normalisation `mean [0.485, 0.456, 0.406]` / `std [0.229, 0.224, 0.225]`, baked into the
traced module.

**Data:** public PlantVillage leaf photographs. Train 43,596 images; evaluation on the
official held-out split at `test/`, 10,709 images; 20 % validation split.

**Reported metric:** **validation accuracy 0.9674105644226074** on the official held-out
split of that dataset.

**Serving behaviour:**
- Uploads are validated as real image content; a non-image (asserted by a `text/plain`
  upload test) is rejected.
- The response gives the top matches with confidence, the supported class list and model
  metadata.
- Confidence below **0.40** is marked **needs review** and routed to the
  expert-consultation path (`MIN_CONFIDENCE_HINT` in `ai_engine/disease_detection/predictor.py`).
- Results are stored with model version, so a later retrain cannot silently rewrite history.
- If no artifact is installed, the endpoint answers 503 and the history row reads
  `model_unavailable`. The API never returns a made-up disease and never calls a leaf
  "healthy" merely because nothing matched.

### Limitations a reviewer must see

- **This is the project's own stated caveat, quoted from the artifact metadata:** "Field
  photos from different cameras, lighting and seasons will score worse - this is not
  production accuracy." PlantVillage images are close-range, single-disease, uncluttered
  laboratory photographs.
- Only the 38 listed classes can be answered. Cotton, groundnut, castor, tur, wheat and
  onion — all important in Gujarat — are **not** in the label set. A Gujarati farmer
  photographing cotton leaf curl will get an out-of-scope answer, not a correct one.
- A photograph cannot detect a systemic or soil-borne problem, nutrient deficiency
  mimicking disease, or pest damage without the insect present.
- Class imbalance per crop varies; per-class precision/recall has **not** been computed and
  published in this repository. Only overall accuracy exists.
- No external validation on Indian field imagery, no comparison against an expert panel,
  and no confusion matrix.

### Required before a pilot

1. Publish per-class precision, recall and F1, plus a confusion matrix, on the held-out
   split — one command's worth of work, and the first thing an reviewer asks for.
2. Evaluate on a field-photo set from Gujarat, ideally labelled by a plant pathologist, and
   report the drop from 0.967 honestly. A large drop is a normal, informative result.
3. Either add the missing Gujarat crops to the label set or make the interface refuse
   out-of-scope crops explicitly rather than returning the nearest supported class.
4. Keep the 0.40 review threshold under active evaluation and record what fraction of
   submissions route to experts.

---

## 3. Multilingual assistant

**Not a trained model.** `ai_engine/assistant/` combines:

- an optional external language-model call (OpenAI-compatible endpoint, key held in backend
  `.env` only, `OPENAI_MODEL` default `gpt-4o-mini`, `AI_REQUEST_TIMEOUT` 30 s), over a
  curated agricultural knowledge base (`knowledge.py`); and
- a **deterministic knowledge-base fallback** used whenever the provider is unconfigured or
  fails.

**Provenance is enforced in the schema:** `assistant.Message.mode` is `"ai"` or
`"fallback"`, and fallback rows keep the `knowledge_entry` id plus `provider_model` for AI
rows. The admin dashboard shows answer counts and fallback share from these rows, so nobody
can present fallback answers as AI quality.

**Languages:** the interface and conversation records support `en`, `hi`, `gu`, `mr`;
`speech.js` uses browser speech recognition and synthesis when the device provides them.
**Translation quality has not been measured** — Gujarati answers are not validated against
an agricultural translator, which means "supports Gujarati" should be read as "accepts and
replies in Gujarati", not "verified Gujarati agronomy".

**Safety handling:** high-impact questions (dose rates, pesticide choice, anything that
could cost a season) should be expert-reviewed, and the escalation path exists as
consultations. There is no automatic gate that forces escalation today — a documented gap
rather than a claim of one.

**Required before a pilot:**

1. A source-attribution rule: every factual answer cites the knowledge entry or an official
   document with its date, and answers with no verified source are visibly marked.
2. An evaluation set of real farmer questions per language, scored by an agronomist, with
   the error rate published.
3. Explicit handling of out-of-scope requests (legal, medical, credit advice) with referral
   text.
4. A decision on provider data residency, or the assistant running with `OPENAI_API_KEY`
   unset and documented as knowledge-base-only.

---

## 4. Cross-cutting claims this project will not make

- No accuracy figure is quoted anywhere in the UI or these documents that is not present in
  an artifact metadata file.
- "Trained" always means trained on the named dataset, with the split published; it never
  implies field validation.
- No claim of government model approval, certification, or departmental endorsement.
- No invented confidence values, no random predictions dressed as inference, and no silent
  substitution when a model is unavailable.
- AI output is advice for a human decision-maker, and the disease and recommendation
  surfaces both route uncertain cases toward an agricultural expert rather than answering
  anyway.

## 5. Reproducing these artifacts

From `backend/`:

```
python manage.py train_crop_model          # writes crop_model.joblib + model_meta.json
python manage.py train_disease_model --framework torch   # writes disease_model.pt + meta
```

Both scripts record version, dataset, split, seed and metrics into their metadata files, so
a regenerated card can be diffed against this one. Keep the metadata files alongside the
artifacts — an artifact without provenance is not evidence of anything.
