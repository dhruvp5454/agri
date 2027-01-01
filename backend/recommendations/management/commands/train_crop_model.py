"""`python manage.py train_crop_model` - trains and stores the crop recommender.

Wraps `ai_engine.crop_recommendation.train.train_model` so the exact same code path is
available as a plain script (`python ai_engine/crop_recommendation/train.py`). Artifacts
are written to `settings.CROP_MODEL_DIR`, which is where the API predictor looks.
"""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from ai_engine.crop_recommendation import dataset as dataset_module
from ai_engine.crop_recommendation import train as trainer


class Command(BaseCommand):
    help = (
        "Train the RandomForest crop recommendation model and write "
        "crop_model.joblib / label_encoder.joblib / model_meta.json into "
        "ai_engine/crop_recommendation/artifacts (settings.CROP_MODEL_DIR)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dataset", default=str(trainer.DATA_FILE),
                            help="Training CSV (default: the real public "
                                 "ai_engine/crop_recommendation/data/Crop_recommendation.csv)")
        parser.add_argument("--regenerate-dataset", action="store_true",
                            help="Train on the deterministic synthetic fallback "
                                 "(data/crops.csv) instead of the real dataset.")
        parser.add_argument("--rows-per-crop", type=int, default=dataset_module.ROWS_PER_CROP)
        parser.add_argument("--seed", type=int, default=dataset_module.SEED)
        parser.add_argument("--n-estimators", type=int, default=trainer.N_ESTIMATORS)
        parser.add_argument("--min-samples-leaf", type=int, default=trainer.MIN_SAMPLES_LEAF,
                            help="Higher values give softer, better-calibrated top-3 probabilities.")
        parser.add_argument("--quiet", action="store_true", help="Print only the accuracy line.")

    def handle(self, *args, **options):
        out_dir = Path(settings.CROP_MODEL_DIR)
        meta = trainer.train_model(
            path=Path(options["dataset"]),
            out_dir=out_dir,
            regenerate_dataset=options["regenerate_dataset"],
            rows_per_crop=options["rows_per_crop"],
            seed=options["seed"],
            n_estimators=options["n_estimators"],
            min_samples_leaf=options["min_samples_leaf"],
            verbose=not options["quiet"],
        )
        if options["quiet"]:
            self.stdout.write(f"accuracy={meta['accuracy']:.4f}")
        self.stdout.write(self.style.SUCCESS(
            f"Crop model version {meta['model_version']} trained on {meta['n_samples']} rows "
            f"({meta['n_classes']} crops), held-out accuracy {meta['accuracy']:.4f}."
        ))
        self.stdout.write(f"API will load artifacts from: {out_dir}")

        # Make the API notice the freshly trained model immediately in dev servers.
        from ai_engine.crop_recommendation import predictor

        predictor.invalidate_cache()
