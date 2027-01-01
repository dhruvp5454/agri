# Installing a real plant-disease classifier

**Nothing is bundled.** `ai_engine/disease_detection/` ships the label catalog, the
image preprocessor and the loading adapters only. Until you place a trained model in
`backend/ai_engine/disease_detection/artifacts/` (= `settings.DISEASE_MODEL_DIR`),
`POST /api/v1/disease-detection/predict/` answers **HTTP 503** and history rows are
stored with `status = "model_unavailable"`. The API never returns a guessed disease.

## Accepted artifacts (pick one)

| File | Loader | What it must be |
|---|---|---|
| `disease_model.pt` | `TorchScriptAdapter` | TorchScript module (`torch.jit.trace`/`script`), input `(N, 3, 224, 224)` floats, output **softmax probabilities** over the classes |
| `disease_model.h5` | `KerasH5Adapter` | Keras/TF image classifier, input `(None, 224, 224, 3)` (or `(None, 3, 224, 224)` auto-detected), softmax over the classes |
| `disease_model.joblib` | `SklearnFeatureAdapter` | scikit-learn estimator/pipeline, **or** a dict bundle `{"model", "labels", "layout", "rescale"}` |

Required extras:
* `.pt` **also** needs `disease_model_meta.json` holding the ordered `labels` list (a
  TorchScript module carries no class names, only output column order).
* `.h5` also needs `disease_model_meta.json` holding the ordered `labels` list (the
  adapter cannot recover class order from an HDF5 file).
* Optional for `.joblib` (labels come from `model.classes_` unless the bundle provides them).

All files live in the same directory; selection order when several exist is
`.pt` → `.joblib` → `.h5`. Restart the dev server (or call `predictor.invalidate_cache()`)
after dropping in a new artifact.

## Recipe A - PyTorch frozen-backbone (recommended; no TensorFlow)

This is exactly what `manage.py train_disease_model --framework torch` does, so the
no-folklore path is one command:

```bash
# PyTorch is an intentional optional dependency; it is NOT in requirements.txt because
# the rest of AgriSathi must run without the ~2.5 GB install.
./.venv/Scripts/python.exe -m pip install torch torchvision

# Point --dataset at a PlantVillage-style folder (one sub-folder per class id, e.g.
# Tomato___Late_blight/) and --test-dataset at the dataset's official held-out folder.
./.venv/Scripts/python.exe manage.py train_disease_model \
  --dataset data/PlantVillage/train --test-dataset data/PlantVillage/test \
  --framework torch --head-epochs 25 --force
```

It extracts frozen MobileNetV3-Small ImageNet features once (no gradients through the
backbone, which is what keeps this CPU-friendly), trains a linear head, then bakes the
ImageNet normalisation into the traced module and saves `disease_model.pt` +
`disease_model_meta.json`. Because normalisation is inside the module, the adapter feeds
plain `0-1` channels-first floats - exactly `array_for_framework(..., rescale=True)`.

Writing your own training loop instead? The output contract is the two lines that matter:

```python
import torch
from torch import nn
mean, std = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]

class Deploy(nn.Module):
    def __init__(self, backbone_features, avgpool, head):
        super().__init__()
        self.extractor = nn.Sequential(backbone_features, avgpool, nn.Flatten())
        self.head = head
        self.register_buffer("mean", torch.tensor(mean).reshape(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(std).reshape(1, 3, 1, 1))

    def forward(self, x):  # x: (N, 3, 224, 224) in 0-1
        return torch.softmax(self.head(self.extractor((x - self.mean) / self.std)), dim=1)

torch.jit.trace(Deploy(...).eval(), torch.rand(1, 3, 224, 224)).save(
    "backend/ai_engine/disease_detection/artifacts/disease_model.pt")
```

The meta file's `labels` **must** be the `ai_engine/disease_detection/labels.py` ids in
the same column order as your final `Dense`/`Linear` layer. PlantVillage's four
`Corn_(maize)___*` folders are aliased to the catalog `Corn___*` ids by
`labels.DATASET_ALIASES`, so write the canonical ids, not the raw folder names.

Known caveat: on Python 3.14 `torch.jit.load` emits a `FutureWarning` ("not supported in
Python 3.14+ and may break") - it works on the pinned `torch 2.14.1+cpu` build this
artifact was produced with, and the adapter loads/serves it correctly today. If a future
torch drops the API, re-export with `torch.export` and update `TorchScriptAdapter`
accordingly; the trainer's `torch.jit.trace` call is the only place to change.

## Recipe B - Keras transfer learning (photos, needs TensorFlow)

```bash
# TensorFlow is an intentional optional dependency; it is NOT in requirements.txt
# because the rest of AgriSathi must run without the ~600 MB install.
./.venv/Scripts/python.exe -m pip install "tensorflow>=2.16"
```

```python
# scripts/train_disease_model.py  (your own file, run with the venv python)
import json
from pathlib import Path
from tensorflow import keras
from tensorflow.keras import layers

ART = Path("backend/ai_engine/disease_detection/artifacts")
IMG = (224, 224)
BATCH = 32
EPOCHS = 8

train_ds = keras.utils.image_dataset_from_directory(
    "data/PlantVillage/train", image_size=IMG, batch_size=BATCH,
    label_mode="categorical", seed=1337, validation_split=0.2, subset="training")
val_ds = keras.utils.image_dataset_from_directory(
    "data/PlantVillage/train", image_size=IMG, batch_size=BATCH,
    label_mode="categorical", seed=1337, validation_split=0.2, subset="validation")
class_names = list(train_ds.class_names)  # PlantVillage folder names, e.g. 'Tomato___Late_blight'

base = keras.applications.MobileNetV2(weights="imagenet", input_shape=(*IMG, 3), include_top=False)
base.trainable = False
inputs = keras.Input(shape=(*IMG, 3))
pre = keras.applications.mobilenet_v2.preprocess_input(inputs)
x = base(pre, training=False)
x = layers.GlobalAveragePooling2D()(x)
x = layers.Dropout(0.25)(x)
outputs = layers.Dense(len(class_names), activation="softmax")(x)
model = keras.Model(inputs, outputs)
model.compile(keras.optimizers.Adam(1e-3), "categorical_crossentropy", metrics=["accuracy"])
model.fit(train_ds, validation_data=val_ds, epochs=EPOCHS)

ART.mkdir(parents=True, exist_ok=True)
model.save(ART / "disease_model.h5")
(ART / "disease_model_meta.json").write_text(json.dumps({
    "labels": class_names,          # REQUIRED, order must match the Dense layer
    "rescale": True,                # array is divided by 255 before predict
    "image_size": list(IMG),
    "num_classes": len(class_names),
    "val_accuracy": float(model.evaluate(val_ds)[-1]),
    "trained_at": "…", "framework": f"keras {keras.__version__}",
    "dataset": "PlantVillage (public) - leaf photos",
}, indent=2), encoding="utf-8")
```

Notes: keep `label_mode="categorical"`; do **not** rescale twice (MobileNetV2's
`preprocess_input` expects 0-255 ints-as-floats, so if you feed it `/255`-normalised
arrays set `"rescale": false` and adjust accordingly); the class names must be the
`ai_engine/disease_detection/labels.py` ids (PlantVillage folder names already are).
If you use a subset of the 38 classes, say so in the meta file - `labels.py` reports the
gap through `predictor`'s `catalog` field, and the API keeps working.

## Recipe C - scikit-learn on image features (no torch, no TensorFlow)

```python
import json
from pathlib import Path
import joblib, numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.metrics import accuracy_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.cluster import KMeans  # optional colour histogram features

X = np.load("features/X.npy")   # shape (n, 224, 224, 3), uint8 arrays stacked
y = np.load("features/y.npy")   # PlantVillage class names
pipeline = make_pipeline(StandardScaler(), SVC(probability=True, gamma="scale"))
pipeline.fit(X.reshape(len(X), -1), y)
split = int(0.2 * len(y)); 
print("holdout accuracy:", accuracy_score(y[:split], pipeline.predict(X[:split].reshape(split, -1))))

ART = Path("backend/ai_engine/disease_detection/artifacts")
joblib.dump({
    "model": pipeline,
    "labels": [str(c) for c in pipeline.classes_],
    "layout": "channels_last",   # the array stays HWC
    "rescale": True,             # float32 / 255 before fit + predict (must match!)
}, ART / "disease_model.joblib")
```

The flattening done at fit time must match the adapter's input: `SklearnFeatureAdapter`
feeds a single `(1, 224, 224, 3)` array with the same layout/rescale flags you declare,
so a pipeline fitted on raw pixel vectors and a pipeline fitted inside a
`FunctionTransformer(flattener)` both work - pick one and keep the flags honest.
A plain estimator is accepted too (`{"model": ...}` optional), in which case labels are
read from `model.classes_`; `predict_proba` is preferred and a hard-label-only estimator
degrades to a one-hot vector (confidence 1.0 - note that in your model card).

## Verify the installation

```bash
cd backend
./.venv/Scripts/python.exe -c "
import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); django.setup()
from django.conf import settings
from ai_engine.disease_detection import predictor
print('dir     :', settings.DISEASE_MODEL_DIR)
print('present :', predictor.model_available())
print('classes :', len(predictor.supported_classes()))
print('adapter :', predictor.load_adapter().kind if predictor.model_available() else '-')
"
```

Then upload a real leaf photo through the API (or a small Django shell script) and check
`GET /api/v1/disease-detection/history/`: the row should have `status="ok"`, a real
`disease_name`, `confidence` and `raw_result` from your model.

## Data + evaluation guidance

* Train/eval on the public **PlantVillage** dataset (38 classes, lab-grade leaf photos)
  or, better, on locally collected photos of your own region. Report per-class F1, not
  just accuracy - `Apple___healthy` vs `Apple___scab` imbalance is the usual trap.
* Keep a truly held-out set from *different* fields/seasons: PlantVillage accuracy
  (~99%) does not transfer to field photos, and the app should not pretend otherwise.
* Publish a model card next to the artifact (`disease_model_meta.json` fields above) and
  keep the farmer-facing disclaimer: AgriSathi suggests a probable disease; confirm with
  your KVK / agriculture officer before spending on chemicals.
