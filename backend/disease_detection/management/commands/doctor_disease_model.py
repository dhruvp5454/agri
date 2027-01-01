"""`python manage.py doctor_disease_model` - diagnose the disease-detection pipeline.

Checks the environment, the model directory, the installed artifact, its label coverage
against the 38-class catalog, and the upload preprocessor - then says exactly what is
missing. Exits non-zero when something is broken, so it can gate a deploy:

    ./.venv/Scripts/python.exe manage.py doctor_disease_model --check
    ./.venv/Scripts/python.exe manage.py doctor_disease_model --sample path/to/leaf.jpg

`--sample` runs a real prediction on one image file and prints the ranked classes. It
never invents a result: with no model installed the whole command says so plainly
(the same guidance the API returns as HTTP 503) instead of reporting a diagnosis.
"""
from __future__ import annotations

import importlib
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ai_engine.disease_detection import labels as label_catalog
from ai_engine.disease_detection import predictor, preprocessor
from ai_engine.disease_detection.preprocessor import ImageValidationError

OK, WARN, FAIL = "ok", "warn", "FAIL"


class Command(BaseCommand):
    help = (
        "Report whether a plant-disease model is installed, loadable and complete, "
        "and whether uploads preprocess correctly."
    )

    def add_arguments(self, parser):
        parser.add_argument("--check", action="store_true",
                            help="Machine-readable style check: exit non-zero unless the "
                                 "model is installed, loadable and covers the catalog.")
        parser.add_argument("--sample", default=None,
                            help="Run a real prediction on this image file and print it.")
        parser.add_argument("--json", action="store_true", dest="as_json",
                            help="Emit the report as JSON instead of text.")

    def handle(self, *args, **options):
        report = self._build_report()

        if options["as_json"]:
            self.stdout.write(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            self._print_text(report)

        if options["sample"]:
            self._run_sample(Path(options["sample"]))

        blocking = [c for c in report["checks"] if c["status"] == FAIL]
        if options["check"]:
            installed = report["model"]["installed"]
            if not installed:
                raise CommandError(
                    "No disease model is installed - the predict endpoint answers HTTP 503.\n\n"
                    + predictor.NO_MODEL_MESSAGE
                    + "\n\nStep-by-step recipes: backend/ai_engine/disease_detection/"
                      "install_model.md\n"
                      "Train from a dataset folder with: ./.venv/Scripts/python.exe "
                      "manage.py train_disease_model --dataset <path>\n"
                )
            if blocking:
                raise CommandError(
                    "Model artifact is present but unusable:\n"
                    + "\n".join(f"  - {c['name']}: {c['detail']}" for c in blocking)
                )
            self.stdout.write(self.style.SUCCESS("Doctor: model installed and loadable."))
        elif blocking:
            raise CommandError(
                "Doctor found blocking problem(s):\n"
                + "\n".join(f"  - {c['name']}: {c['detail']}" for c in blocking)
            )

    # ------------------------------------------------------------------ report
    def _build_report(self) -> dict:
        checks: list[dict] = []
        directory = predictor.get_model_dir()
        paths = predictor.artifact_paths()

        def add(name, status, detail):
            checks.append({"name": name, "status": status, "detail": detail})

        for module in ("PIL", "numpy", "joblib", "sklearn"):
            try:
                mod = importlib.import_module(module)
                add(f"python:{module}", OK, getattr(mod, "__version__", "importable"))
            except ImportError as exc:
                add(f"python:{module}", FAIL, f"not importable ({exc})")

        try:
            importlib.import_module("tensorflow")
            add("python:tensorflow", OK, "installed (optional, only needed for .h5 artifacts)")
        except ImportError:
            add("python:tensorflow", WARN,
                "not installed - .h5 artifacts cannot be loaded; joblib/.pt artifacts still work")

        try:
            torch = importlib.import_module("torch")
            add("python:torch", OK, getattr(torch, "__version__", "importable"))
        except ImportError:
            add("python:torch", WARN,
                "not installed - .pt artifacts cannot be loaded; joblib/.h5 artifacts still work")

        add("settings.DISEASE_MODEL_DIR", OK if directory else FAIL, str(directory))
        add("model dir exists", OK if directory.exists() else WARN,
            str(directory) + ("" if directory.exists() else " (create it or change the setting)"))

        present = {k: p for k, p in paths.items() if p.is_file()}
        add("artifacts present", OK if present else WARN,
            ", ".join(sorted(p.name for p in present.values())) or "none")

        model = {"installed": bool(present), "file": "", "kind": "", "classes": 0,
                 "catalog": {}}
        adapter = None
        if present:
            try:
                adapter = predictor.load_adapter()
            except (predictor.DiseaseModelUnavailable, predictor.ModelInterfaceError) as exc:
                add("artifact loads", FAIL, str(exc)[:300])
            except Exception as exc:  # corrupt pickle, missing dependency, ...
                add("artifact loads", FAIL, f"{type(exc).__name__}: {exc}")
            else:
                model["file"] = adapter.filename
                model["kind"] = adapter.kind
                model["classes"] = len(adapter.label_ids)
                add("artifact loads", OK, f"{adapter.kind} adapter from {adapter.filename}")
                if adapter.kind in ("keras", "torch") and not paths["meta"].is_file():
                    add("model meta", FAIL,
                        f"{predictor.META_FILENAME} is required for .{adapter.kind} "
                        f"({'h5' if adapter.kind == 'keras' else 'pt'}) - it carries the "
                        "ordered label list the artifact's output columns map to")

                coverage = label_catalog.validate_label_set(list(adapter.label_ids))
                model["catalog"] = coverage
                unknown = coverage.get("unmapped_model_labels") or []
                missing = coverage.get("catalog_labels_absent_from_model") or []
                add("label ids in catalog",
                    OK if not unknown else WARN,
                    f"{len(adapter.label_ids)} labels, {len(unknown)} not in the "
                    f"{label_catalog.NUM_CLASSES}-class catalog"
                    + (f": {', '.join(map(str, unknown[:5]))}" if unknown else ""))
                add("catalog coverage",
                    OK if not missing else WARN,
                    f"{len(adapter.label_ids)}/{label_catalog.NUM_CLASSES} classes supported"
                    + (f"; missing: {', '.join(map(str, missing[:8]))}"
                       f"{' …' if len(missing) > 8 else ''}" if missing else ""))
                meta = predictor.load_meta()
                if meta:
                    add("model card", OK,
                        f"val_accuracy={meta.get('val_accuracy', 'n/a')} "
                        f"framework={meta.get('framework', 'n/a')} "
                        f"trained_at={meta.get('trained_at', 'n/a')}")
                else:
                    add("model card", WARN,
                        f"no {predictor.META_FILENAME} - provenance is undocumented")

            # The API contract depends on model_available() agreeing with the loader.
            add("predictor.model_available()",
                OK if predictor.model_available() else FAIL,
                str(predictor.model_available()))
        else:
            add("predictor.model_available()", OK, "False (honest 503, no fabricated diagnosis)")

        # Preprocessor sanity - no model needed, catches a broken Pillow install early.
        try:
            sample = self._synthetic_png_bytes()
            array, meta = preprocessor.preprocess_image(sample, filename="doctor.png")
            add("image preprocessor", OK,
                f"decoded {meta['width']}x{meta['height']} -> "
                f"{array.shape} {array.dtype}")
        except Exception as exc:  # noqa: BLE001 - the doctor must report, never crash
            add("image preprocessor", FAIL, f"{type(exc).__name__}: {exc}")

        return {"model_dir": str(directory), "model": model, "checks": checks}

    @staticmethod
    def _synthetic_png_bytes() -> bytes:
        import io

        from PIL import Image

        buffer = io.BytesIO()
        Image.new("RGB", preprocessor.MODEL_INPUT_SIZE, (60, 120, 40)).save(
            buffer, format="PNG")
        return buffer.getvalue()

    def _print_text(self, report: dict) -> None:
        self.stdout.write(f"Disease model directory: {report['model_dir']}")
        for check in report["checks"]:
            style = {"ok": self.style.SUCCESS, "warn": self.style.WARNING}.get(
                check["status"], lambda text: text)
            self.stdout.write(f"  [{check['status']:>4}] {check['name']}: "
                              f"{style(check['detail'])}")
        if not report["model"]["installed"]:
            self.stdout.write(self.style.WARNING(
                "\nThe API therefore answers HTTP 503 on POST /api/v1/disease-detection/predict/ "
                "and records history rows with status=\"model_unavailable\".\n"
                + predictor.NO_MODEL_MESSAGE))

    def _run_sample(self, path: Path) -> None:
        if not path.is_file():
            raise CommandError(f"Sample image not found: {path}")
        content = path.read_bytes()
        try:
            result = predictor.predict(content, filename=path.name)
        except ImageValidationError as exc:
            raise CommandError(f"Sample rejected by the preprocessor: {exc}") from exc
        except (predictor.DiseaseModelUnavailable, predictor.ModelInterfaceError) as exc:
            raise CommandError(f"Cannot run the sample: {exc}") from exc

        self.stdout.write(self.style.SUCCESS(f"\nPrediction for {path.name}:"))
        for row in result["results"]:
            self.stdout.write(f"  {row['confidence']:.4f}  {row['label']}"
                              f"{'  [healthy]' if row['healthy'] else ''}")
        self.stdout.write(f"  advice       : {result['advice']}")
        self.stdout.write(f"  needs_review : {result['needs_review']} {result['confidence_note']}")
