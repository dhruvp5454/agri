"""`python manage.py train_disease_model` - train a real leaf-disease classifier.

This command exists so the documented path from "no model" to "working model" is a
single command instead of folklore. It is honest about what it needs:

* a PlantVillage-style image folder (`--dataset /path/to/train`) whose sub-folder
  names are the canonical `Crop___Disease` class ids used by
  `ai_engine/disease_detection/labels.py`;
* PyTorch + torchvision for `--framework torch` (the default; an optional extra,
  deliberately not in requirements.txt), TensorFlow/Keras for `--framework keras`
  (also optional), or just scikit-learn for `--framework sklearn`.

Nothing is bundled, so running it without a dataset raises `CommandError` with the same
guidance the API gives as HTTP 503, plus the location of `install_model.md`. It never
writes a placeholder artifact and never fakes an accuracy number.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ai_engine.disease_detection import labels as label_catalog
from ai_engine.disease_detection import predictor
from ai_engine.disease_detection.preprocessor import MODEL_INPUT_SIZE

# Where a downloaded PlantVillage archive is usually unpacked, tried in order so a bare
# `train_disease_model` gives helpful candidates instead of a confusing "not found".
BACKEND_ROOT = Path(settings.BASE_DIR)
DATASET_CANDIDATES = (
    BACKEND_ROOT / "data" / "PlantVillage" / "train",
    BACKEND_ROOT / "data" / "PlantVillage",
    BACKEND_ROOT.parent / "data" / "PlantVillage" / "train",
    BACKEND_ROOT.parent / "data",
)

NO_DATASET_HELP = (
    "AgriSathi does not bundle disease images or a trained classifier, so there is "
    "nothing to train from yet. Download the public PlantVillage image archive and point "
    "--dataset at the folder that contains one sub-folder per class, e.g.:\n"
    "\n"
    "    <dataset>/Tomato___Late_blight/  *.jpg\n"
    "    <dataset>/Potato___Early_blight/ *.jpg\n"
    "\n"
    "Then re-run: ./.venv/Scripts/python.exe manage.py train_disease_model "
    "--dataset data/PlantVillage/train\n"
    "\n"
    "Full recipes and the artifact contract: backend/ai_engine/disease_detection/"
    "install_model.md\n"
    "Until a real artifact exists, POST /api/v1/disease-detection/predict/ answers HTTP "
    "503 and history rows are stored with status=\"model_unavailable\"."
)


def candidate_dirs() -> list[Path]:
    return [p for p in DATASET_CANDIDATES if p.exists()]


def flatten_pixels(batch):
    """Module-level so the sklearn pipeline is picklable (joblib, not cloudpickle).

    `(n, H, W, 3)` float32 -> `(n, H*W*3)`, matching what SklearnFeatureAdapter feeds
    through `array_for_framework` at prediction time.
    """
    import numpy as np

    array = np.asarray(batch, dtype=np.float32)
    return array.reshape(len(array), -1)


def discover_classes(root: Path) -> tuple[list[tuple[str, Path]], list[str], int]:
    """Return (known class dirs, unknown folder names, image count).

    Folder names are mapped onto the catalog id via `labels.canonical_id`, so the
    PlantVillage `Corn_(maize)___*` folders become the catalog `Corn___*` ids and the
    artifact's label list matches what the API serves.
    """
    known: list[tuple[str, Path]] = []
    unknown: list[str] = []
    images = 0
    seen: set[str] = set()
    for entry in sorted(p for p in root.iterdir() if p.is_dir()):
        folder_id = entry.name.strip()
        class_id = label_catalog.canonical_id(folder_id)
        if class_id is None:
            unknown.append(entry.name)
            continue
        if class_id in seen:
            unknown.append(f"{entry.name} (duplicate of {class_id}, ignored)")
            continue
        count = sum(1 for f in entry.iterdir()
                    if f.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"})
        if count == 0:
            unknown.append(f"{entry.name} (no readable images)")
            continue
        known.append((class_id, entry))
        seen.add(class_id)
        images += count
    return known, unknown, images


class Command(BaseCommand):
    help = (
        "Train a PlantVillage leaf-disease classifier into settings.DISEASE_MODEL_DIR "
        "(disease_model.h5 or disease_model.joblib + disease_model_meta.json)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dataset", default=None,
                            help="Folder with one sub-folder per PlantVillage class id.")
        parser.add_argument("--test-dataset", default=None,
                            help="Optional independent held-out folder. When given, the "
                                 "framework evaluates on this folder instead of a random "
                                 "split of --dataset (use the dataset's official test split).")
        parser.add_argument("--framework", choices=("torch", "keras", "sklearn"),
                            default="torch",
                            help="torch = frozen ImageNet backbone + linear head (default, "
                                 "recommended); keras = transfer learning on images; "
                                 "sklearn = pixel-vector baseline.")
        parser.add_argument("--epochs", type=int, default=8,
                            help="Epochs for --framework keras.")
        parser.add_argument("--head-epochs", type=int, default=25,
                            help="Epochs for the linear head under --framework torch.")
        parser.add_argument("--batch-size", type=int, default=32)
        parser.add_argument("--image-size", type=int, default=MODEL_INPUT_SIZE[0])
        parser.add_argument("--seed", type=int, default=1337)
        parser.add_argument("--validation-split", type=float, default=0.2)
        parser.add_argument("--limit-per-class", type=int, default=0,
                            help="Cap images per class (0 = no cap). sklearn needs a cap on CPU boxes.")
        parser.add_argument("--components", type=int, default=220,
                            help="PCA components for --framework sklearn.")
        parser.add_argument("--out-dir", default=None,
                            help="Override settings.DISEASE_MODEL_DIR for the artifact.")
        parser.add_argument("--force", action="store_true",
                            help="Overwrite an existing artifact.")

    def handle(self, *args, **options):
        root = self._resolve_dataset(options["dataset"])
        known, unknown, image_count = discover_classes(root)
        if not known:
            raise CommandError(
                f"No PlantVillage-style class folders found under {root}. Folders that did "
                f"not match the {label_catalog.NUM_CLASSES}-label catalog: "
                f"{', '.join(unknown[:15]) or '(none)'}.\n\n{NO_DATASET_HELP}"
            )

        self.stdout.write(f"Dataset      : {root}")
        self.stdout.write(f"Classes found: {len(known)} / {label_catalog.NUM_CLASSES}")
        self.stdout.write(f"Images found : {image_count}")
        if unknown:
            self.stdout.write(self.style.WARNING(
                f"Ignored {len(unknown)} folder(s) not in the catalog: "
                f"{', '.join(unknown[:10])}"
            ))
        missing = label_catalog.NUM_CLASSES - len(known)
        if missing:
            self.stdout.write(self.style.WARNING(
                f"{missing} catalog class(es) are absent from this dataset - the artifact "
                "will only cover the classes it was trained on. The API reports that gap "
                "in the `catalog` field; it never invents a class."
            ))

        out_dir = Path(options["out_dir"] or settings.DISEASE_MODEL_DIR)
        out_dir.mkdir(parents=True, exist_ok=True)
        artifact_name = {"torch": predictor.PT_FILENAME, "keras": predictor.H5_FILENAME}.get(
            options["framework"], predictor.JOBLIB_FILENAME)
        artifact = out_dir / artifact_name
        if artifact.exists() and not options["force"]:
            raise CommandError(
                f"{artifact} already exists. Re-run with --force to overwrite it."
            )

        if options["framework"] == "torch":
            meta = self._train_torch(root, known, options, out_dir)
        elif options["framework"] == "keras":
            meta = self._train_keras(root, known, options, out_dir)
        else:
            meta = self._train_sklearn(known, options, out_dir)

        predictor.invalidate_cache()
        self.stdout.write(self.style.SUCCESS(
            f"Trained {artifact.name} over {meta['num_classes']} classes, "
            f"held-out accuracy {meta['val_accuracy']:.4f}."
        ))
        self.stdout.write(f"Model card   : {out_dir / predictor.META_FILENAME}")
        self.stdout.write("Verify with  : ./.venv/Scripts/python.exe manage.py "
                          "doctor_disease_model --check")

    # ------------------------------------------------------------------ dataset
    def _resolve_dataset(self, raw: str | None) -> Path:
        if raw:
            root = Path(raw)
            if not root.is_absolute():
                root = (BACKEND_ROOT / raw).resolve()
            if not root.is_dir():
                raise CommandError(f"Dataset folder not found: {root}\n\n{NO_DATASET_HELP}")
            return root
        for candidate in DATASET_CANDIDATES:
            if candidate.is_dir() and any(p.is_dir() for p in candidate.iterdir()):
                return candidate
        tried = "\n".join(f"    {p}" for p in DATASET_CANDIDATES)
        existing = candidate_dirs()
        note = (" Nothing class-like was found in the folders that do exist:\n" + tried
                if existing else " None of the default locations exist:\n" + tried)
        raise CommandError(NO_DATASET_HELP + note)

    def _base_meta(self, known, options, framework: str) -> dict:
        return {
            "framework": framework,
            "labels": [class_id for class_id, _ in known],
            "num_classes": len(known),
            "image_size": [options["image_size"], options["image_size"]],
            "rescale": True,
            "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "dataset": "PlantVillage (public leaf photos) - see install_model.md",
            "seed": options["seed"],
            "validation_split": options["validation_split"],
            "provenance": (
                "Trained locally by manage.py train_disease_model. Accuracy is measured on a "
                "random split of the same dataset, so field photos from different cameras, "
                "lighting and seasons will score worse - do not treat this number as "
                "production accuracy."
            ),
        }

    # ------------------------------------------------------------------ torch
    def _train_torch(self, root, known, options, out_dir) -> dict:
        """Frozen ImageNet backbone (MobileNetV3-Small) -> linear head, traced to `.pt`.

        Backbone features are extracted once (no gradient flows through the backbone),
        which is what makes this tractable on a CPU-only box. Input normalisation is
        baked into the traced module so the adapter feeds plain 0-1 channels-first
        floats - exactly what `array_for_framework(..., rescale=True)` produces. Images
        are downscaled with the same Pillow LANCZOS resampler the API's preprocessor
        uses, so the held-out accuracy measures the pipeline that actually serves.
        """
        try:
            import torch
            from torch import nn
            from torch.utils.data import DataLoader, Dataset
            from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small
        except ImportError as exc:
            raise CommandError(
                "--framework torch needs PyTorch + torchvision, which are optional extras "
                "and are not installed here.\n\n"
                "  ./.venv/Scripts/python.exe -m pip install torch torchvision\n\n"
                f"(import error: {exc})"
            ) from exc

        import numpy as np
        from PIL import Image

        size = int(options["image_size"])
        batch = int(options["batch_size"])
        cap = int(options["limit_per_class"])
        seed = int(options["seed"])
        head_epochs = int(options["head_epochs"])
        torch.manual_seed(seed)

        label_ids = [class_id for class_id, _ in known]
        class_to_idx = {class_id: index for index, class_id in enumerate(label_ids)}

        def collect(folder: Path, cap_per_class: int) -> list[tuple[Path, str]]:
            samples: list[tuple[Path, str]] = []
            for entry in sorted(p for p in Path(folder).iterdir() if p.is_dir()):
                class_id = label_catalog.canonical_id(entry.name.strip())
                if class_id is None:
                    continue
                files = sorted(f for f in entry.iterdir()
                               if f.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"})
                if cap_per_class:
                    files = files[:cap_per_class]
                samples.extend((f, class_id) for f in files)
            return samples

        train_samples = collect(root, cap)
        if len(train_samples) < 40:
            raise CommandError(
                f"Only {len(train_samples)} usable training images were found - too few to "
                "train. Check --limit-per-class and the dataset folder."
            )

        test_option = options.get("test_dataset")
        if test_option:
            test_root = Path(test_option)
            if not test_root.is_absolute():
                test_root = (BACKEND_ROOT / test_root).resolve()
            if not test_root.is_dir():
                raise CommandError(f"--test-dataset folder not found: {test_root}")
            raw_test = collect(test_root, 0)
            evaluation = (f"official held-out split at '{test_root.name}'")
            test_samples = [(p, c) for p, c in raw_test if c in class_to_idx]
            dropped = len(raw_test) - len(test_samples)
            if dropped:
                self.stdout.write(self.style.WARNING(
                    f"Dropped {dropped} evaluation image(s) whose class is absent from the "
                    "training set (the model cannot output that class)."
                ))
        else:
            import random

            rng = random.Random(seed)
            by_class: dict[str, list[Path]] = {}
            for path, class_id in train_samples:
                by_class.setdefault(class_id, []).append(path)
            split = float(options["validation_split"])
            test_samples, train_samples = [], []
            for class_id, paths in by_class.items():
                ordered = sorted(paths)
                rng.shuffle(ordered)
                cut = max(1, int(len(ordered) * split))
                test_samples.extend((p, class_id) for p in ordered[:cut])
                train_samples.extend((p, class_id) for p in ordered[cut:])
            evaluation = f"random {split:.0%} split of the training folder"

        mean = [0.485, 0.456, 0.406]
        std = [0.229, 0.224, 0.225]
        mean_tensor = torch.tensor(mean).reshape(3, 1, 1)
        std_tensor = torch.tensor(std).reshape(3, 1, 1)

        # Mirror `preprocessor.preprocess_image` exactly (Pillow LANCZOS downscale to the
        # model size, then 0-1 channels-first floats) and pre-apply the ImageNet
        # normalisation the backbone was trained with. The served TorchScript module
        # normalises before the backbone, so normalising here too keeps the head fitted to
        # exactly the features it will see in production - otherwise the reported held-out
        # accuracy describes a pipeline that is never actually deployed.
        def to_model_tensor(image: Image.Image):
            rgb = image.convert("RGB")
            if rgb.size != (size, size):
                rgb = rgb.resize((size, size), Image.LANCZOS)
            array = np.asarray(rgb, dtype=np.uint8)
            tensor = torch.from_numpy(array).permute(2, 0, 1).float().div_(255.0)
            return (tensor - mean_tensor) / std_tensor

        class FolderDataset(Dataset):
            def __init__(self, samples: list[tuple[Path, str]]):
                self.samples = samples

            def __len__(self) -> int:
                return len(self.samples)

            def __getitem__(self, index: int):
                path, class_id = self.samples[index]
                with Image.open(path) as image:
                    tensor = to_model_tensor(image)
                return tensor, class_to_idx[class_id]

        try:
            weights = MobileNet_V3_Small_Weights.IMAGENET1K_V1
            backbone = mobilenet_v3_small(weights=weights)
        except Exception as exc:  # weight download needs network on first run
            raise CommandError(
                "Could not load the MobileNetV3-Small ImageNet weights (the first run "
                f"downloads them, so this needs network access): {exc}"
            ) from exc

        extractor = nn.Sequential(backbone.features, backbone.avgpool, nn.Flatten()).eval()
        for parameter in extractor.parameters():
            parameter.requires_grad = False

        def embed(samples):
            loader = DataLoader(FolderDataset(samples), batch_size=batch, shuffle=False)
            features, targets = [], []
            with torch.no_grad():
                for index, (inputs, labels) in enumerate(loader, 1):
                    features.append(extractor(inputs))
                    targets.append(labels)
                    if index % 20 == 0:
                        self.stdout.write(
                            f"  {min(index * batch, len(samples))}/{len(samples)} images",
                            ending="\r")
            return torch.cat(features), torch.cat(targets)

        self.stdout.write(f"Extracting frozen-backbone features for "
                          f"{len(train_samples)} training images...")
        x_train, y_train = embed(train_samples)
        self.stdout.write(f"Extracting features for {len(test_samples)} evaluation images...")
        x_test, y_test = embed(test_samples)

        embedding_dim = int(x_train.shape[1])
        head = nn.Linear(embedding_dim, len(label_ids))
        optimiser = torch.optim.Adam(head.parameters(), lr=1e-3, weight_decay=1e-4)
        loss_fn = nn.CrossEntropyLoss()
        for epoch in range(1, head_epochs + 1):
            head.train()
            order = torch.randperm(len(x_train))
            epoch_loss = 0.0
            for start in range(0, len(x_train), 256):
                selection = order[start:start + 256]
                optimiser.zero_grad()
                loss = loss_fn(head(x_train[selection]), y_train[selection])
                loss.backward()
                optimiser.step()
                epoch_loss += float(loss) * len(selection)
            if epoch % 5 == 0 or epoch == head_epochs:
                head.eval()
                with torch.no_grad():
                    running = float((head(x_test).argmax(dim=1) == y_test).float().mean())
                self.stdout.write(
                    f"  epoch {epoch:3d}/{head_epochs}  loss {epoch_loss / len(x_train):.4f}"
                    f"  held-out accuracy {running:.4f}")

        head.eval()
        with torch.no_grad():
            accuracy = float((head(x_test).argmax(dim=1) == y_test).float().mean())

        class Deploy(nn.Module):
            def __init__(self):
                super().__init__()
                self.extractor = extractor
                self.head = head
                self.register_buffer("mean", torch.tensor(mean).reshape(1, 3, 1, 1))
                self.register_buffer("std", torch.tensor(std).reshape(1, 3, 1, 1))

            def forward(self, inputs):
                normalised = (inputs - self.mean) / self.std
                return torch.softmax(self.head(self.extractor(normalised)), dim=1)

        deploy = Deploy().eval()
        with torch.no_grad():
            traced = torch.jit.trace(deploy, torch.rand(1, 3, size, size))
        traced.save(str(out_dir / predictor.PT_FILENAME))

        meta = self._base_meta([(class_id, None) for class_id in label_ids], options, "torch")
        meta.update({
            "val_accuracy": accuracy,
            "backbone": "mobilenet_v3_small with ImageNet IMAGENET1K_V1 weights (frozen)",
            "embedding_dim": embedding_dim,
            "head": "nn.Linear trained on cached backbone features",
            "n_train": len(train_samples),
            "n_test": len(test_samples),
            "torch_version": torch.__version__,
            "normalization": {"mean": mean, "std": std,
                              "input_scale": "0-1 (the adapter divides by 255)"},
            "evaluation": evaluation,
            "note": ("Frozen ImageNet features + linear head; normalisation is baked into "
                     "the traced TorchScript module."),
            "provenance": (
                f"Trained locally by manage.py train_disease_model on the images under "
                f"'{root.name}'; accuracy measured on the {evaluation} "
                f"({len(test_samples)} images). Field photos from different cameras, "
                "lighting and seasons will score worse - this is not production accuracy."
            ),
        })
        self._write_meta(out_dir, meta)
        return meta

    # ------------------------------------------------------------------ keras
    def _train_keras(self, root, known, options, out_dir) -> dict:
        try:
            from tensorflow import keras  # type: ignore
        except ImportError as exc:
            raise CommandError(
                "--framework keras needs TensorFlow/Keras, which is an optional extra and is "
                "not installed here.\n\n"
                "  ./.venv/Scripts/python.exe -m pip install \"tensorflow>=2.16\"\n\n"
                f"Or train the scikit-learn baseline instead:\n"
                f"  ./.venv/Scripts/python.exe manage.py train_disease_model "
                f"--dataset {root} --framework sklearn --limit-per-class 200\n"
                f"(import error: {exc})"
            ) from exc

        from tensorflow import data as tf_data  # type: ignore
        from tensorflow.keras import layers  # type: ignore

        size = int(options["image_size"])
        batch = int(options["batch_size"])
        split = float(options["validation_split"])
        seed = int(options["seed"])
        train_ds = keras.utils.image_dataset_from_directory(
            str(root), image_size=(size, size), batch_size=batch, label_mode="categorical",
            seed=seed, validation_split=split, subset="training", shuffle=True)
        val_ds = keras.utils.image_dataset_from_directory(
            str(root), image_size=(size, size), batch_size=batch, label_mode="categorical",
            seed=seed, validation_split=split, subset="validation", shuffle=True)
        class_names = [str(c) for c in train_ds.class_names]
        if set(class_names) != {c for c, _ in known}:
            self.stdout.write(self.style.WARNING(
                "Keras inferred a different class set than the catalog scan; using the "
                f"model's own order ({len(class_names)} classes)."
            ))

        base = keras.applications.MobileNetV2(weights="imagenet",
                                              input_shape=(size, size, 3), include_top=False)
        base.trainable = False
        inputs = keras.Input(shape=(size, size, 3))
        x = base(keras.applications.mobilenet_v2.preprocess_input(inputs), training=False)
        x = layers.GlobalAveragePooling2D()(x)
        x = layers.Dropout(0.25)(x)
        outputs = layers.Dense(len(class_names), activation="softmax")(x)
        model = keras.Model(inputs, outputs)
        model.compile(keras.optimizers.Adam(1e-3), "categorical_crossentropy",
                      metrics=["accuracy"])
        model.fit(train_ds.prefetch(tf_data.AUTOTUNE),
                  validation_data=val_ds.prefetch(tf_data.AUTOTUNE),
                  epochs=int(options["epochs"]))
        loss, accuracy = model.evaluate(val_ds.prefetch(tf_data.AUTOTUNE), verbose=0)[:2]

        model.save(out_dir / predictor.H5_FILENAME)
        meta = self._base_meta([(c, None) for c in class_names], options, "keras")
        meta.update({"val_accuracy": float(accuracy), "val_loss": float(loss),
                     "keras_version": keras.__version__})
        self._write_meta(out_dir, meta)
        return meta

    # ------------------------------------------------------------------ sklearn
    def _train_sklearn(self, known, options, out_dir) -> dict:
        import joblib
        import numpy as np
        from sklearn.decomposition import PCA
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import accuracy_score
        from sklearn.model_selection import train_test_split
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import FunctionTransformer, StandardScaler

        from ai_engine.disease_detection.preprocessor import preprocess_image

        cap = int(options["limit_per_class"])
        size = int(options["image_size"])
        images: list[np.ndarray] = []
        targets: list[str] = []
        skipped = 0
        for class_id, folder in known:
            files = sorted(f for f in folder.iterdir()
                           if f.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"})
            if cap:
                files = files[:cap]
            for path in files:
                try:
                    array, _ = preprocess_image(path.read_bytes(), filename=path.name,
                                                size=(size, size))
                except Exception:  # unreadable file -> reported, never silently trusted
                    skipped += 1
                    continue
                # float32 /255, exactly what SklearnFeatureAdapter feeds at predict time
                images.append(array.astype(np.float32) / 255.0)
                targets.append(class_id)
        if skipped:
            self.stdout.write(self.style.WARNING(f"Skipped {skipped} unreadable image file(s)."))
        if len(images) < 40:
            raise CommandError(
                f"Only {len(images)} usable images were loaded - too few to train. Check the "
                f"--limit-per-class value and the dataset folder."
            )

        X = np.asarray(images, dtype=np.float32)
        y = np.asarray(targets, dtype=str)
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=float(options["validation_split"]), random_state=int(options["seed"]),
            stratify=y)

        pipeline = make_pipeline(
            FunctionTransformer(flatten_pixels, validate=False),
            StandardScaler(with_mean=False),
            PCA(n_components=int(options["components"]), random_state=int(options["seed"])),
            LogisticRegression(max_iter=1500, C=4.0, random_state=int(options["seed"])),
        )
        self.stdout.write(f"Fitting sklearn baseline on {X_train.shape[0]} images "
                          f"({X_train.shape[1:]} each)...")
        pipeline.fit(X_train, y_train)
        accuracy = float(accuracy_score(y_test, pipeline.predict(X_test)))

        bundle = {
            "model": pipeline,
            "labels": [str(c) for c in pipeline.classes_],
            "layout": "channels_last",  # the array stays (H, W, 3)
            "rescale": True,            # adapter divides by 255, exactly as done here
        }
        self._atomic_joblib(bundle, out_dir / predictor.JOBLIB_FILENAME)
        meta = self._base_meta(known, options, "sklearn")
        meta["rescale"] = False
        meta["val_accuracy"] = accuracy
        meta["n_train"] = int(X_train.shape[0])
        meta["n_test"] = int(X_test.shape[0])
        meta["note"] = ("Feature pipeline is FunctionTransformer(flatten) -> StandardScaler "
                        "-> PCA -> LogisticRegression on float32 pixels already divided by 255; "
                        "store it with rescale=False so the adapter matches training.")
        self._write_meta(out_dir, meta)
        return meta

    # ------------------------------------------------------------------ meta
    def _write_meta(self, out_dir: Path, meta: dict) -> None:
        (out_dir / predictor.META_FILENAME).write_text(
            json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
