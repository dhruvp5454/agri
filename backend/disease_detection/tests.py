"""Tests for plant-disease detection (Feature 7).

Every upload path is exercised with real image bytes produced by Pillow, and the
"no model installed" behaviour is asserted explicitly: the API must answer 503 and
must never invent a disease.
"""
import io
import json
import shutil
import tempfile
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from ai_engine.disease_detection import labels as label_catalog
from ai_engine.disease_detection import preprocessor
from ai_engine.disease_detection import predictor as disease_predictor
from disease_detection.models import Prediction

PREDICT_URL = "/api/v1/disease-detection/predict/"
HISTORY_URL = "/api/v1/disease-detection/history/"

_MODEL_DIR = Path(settings.DISEASE_MODEL_DIR)
_PT_ARTIFACT = _MODEL_DIR / disease_predictor.PT_FILENAME
_META_ARTIFACT = _MODEL_DIR / disease_predictor.META_FILENAME
TORCH_MODEL_PRESENT = _PT_ARTIFACT.is_file() and _META_ARTIFACT.is_file()

FAKE_OUTCOME = {
    "disease_name": "Tomato late blight",
    "label": "Tomato___Late_blight",
    "crop": "Tomato",
    "confidence": 0.87234,
    "healthy": False,
    "advice": "Urgent: rogue plants fast, systemic fungicide, avoid evening irrigation.",
    "results": [
        {"label": "Tomato___Late_blight", "disease": "Tomato late blight", "crop": "Tomato",
         "confidence": 0.87234, "healthy": False},
        {"label": "Tomato___Early_blight", "disease": "Tomato early blight", "crop": "Tomato",
         "confidence": 0.09, "healthy": False},
    ],
    "needs_review": False,
    "confidence_note": "",
    "model_file": "disease_model.h5",
    "model_kind": "keras",
    "crop_hint": "tomato",
    "image": {"format": "PNG", "width": 80, "height": 80},
    "catalog": {"expected_classes": 38, "model_classes": 38},
    "raw_labels": {"Tomato___Late_blight": 0.87234},
}


def image_bytes(fmt="PNG", size=(80, 80), color=(28, 110, 42)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format=fmt)
    return buffer.getvalue()


_CONTENT_TYPES = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}


def upload_image(name="leaf.png", fmt="PNG", content=None, size=(80, 80)):
    return SimpleUploadedFile(
        name,
        content if content is not None else image_bytes(fmt=fmt, size=size),
        content_type=_CONTENT_TYPES[fmt],
    )


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix="agrisathi-test-media-"))
class DiseaseDetectionApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("rama", "r@example.com", "StrongPass!234")
        self.other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.media_root = Path(settings.MEDIA_ROOT)

    def tearDown(self):
        shutil.rmtree(self.media_root / "disease_images", ignore_errors=True)

    # --- auth -----------------------------------------------------------------
    def test_predict_requires_authentication(self):
        anon = APIClient()
        res = anon.post(PREDICT_URL, {"image": upload_image()}, format="multipart")
        self.assertEqual(res.status_code, 401)

    def test_history_requires_authentication(self):
        self.assertEqual(APIClient().get(HISTORY_URL).status_code, 401)

    # --- upload validation ----------------------------------------------------
    def test_rejects_non_image_bytes_with_matching_extension(self):
        res = self.client.post(
            PREDICT_URL,
            {"image": SimpleUploadedFile("leaf.png", b"definitely not an image, just text",
                                        content_type="image/png")},
            format="multipart",
        )
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.data["success"])
        self.assertEqual(res.data["error"]["code"], "invalid_image")
        # A non-image is refused outright - nothing is stored.
        self.assertEqual(Prediction.objects.count(), 0)

    def test_rejects_unsupported_extension(self):
        res = self.client.post(
            PREDICT_URL,
            {"image": SimpleUploadedFile("notes.txt", image_bytes(), content_type="text/plain")},
            format="multipart",
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("image", res.data["error"]["errors"])

    def test_rejects_oversize_upload(self):
        # A real PNG padded past the 5 MB byte limit: byte-level check must catch it.
        content = image_bytes() + b"\x00" * (preprocessor.MAX_BYTES + 1024)
        res = self.client.post(PREDICT_URL, {"image": upload_image(content=content)},
                               format="multipart")
        self.assertEqual(res.status_code, 400)
        self.assertIn("too large", str(res.data["error"]).lower())
        self.assertEqual(Prediction.objects.count(), 0)

    def test_rejects_missing_image_field(self):
        res = self.client.post(PREDICT_URL, {"crop_hint": "tomato"}, format="multipart")
        self.assertEqual(res.status_code, 400)

    def test_accepts_jpeg_and_webp_photos(self):
        for name, fmt in (("leaf.jpg", "JPEG"), ("leaf.webp", "WEBP")):
            with mock.patch.object(disease_predictor, "model_available", return_value=False):
                res = self.client.post(PREDICT_URL, {"image": upload_image(name, fmt)},
                                       format="multipart")
            # The photo itself is valid in both cases; only the model is missing.
            self.assertEqual(res.status_code, 503, (fmt, res.data))
            self.assertEqual(Prediction.objects.count(), 1)
            Prediction.objects.all().delete()

    # --- honest 503 when no classifier is installed ---------------------------
    def test_valid_photo_without_model_returns_503_and_records_attempt(self):
        with mock.patch.object(disease_predictor, "model_available", return_value=False):
            res = self.client.post(PREDICT_URL, {"image": upload_image(), "crop_hint": "tomato"},
                                   format="multipart")
        self.assertEqual(res.status_code, 503)
        self.assertFalse(res.data["success"])
        self.assertEqual(res.data["error"]["code"], "service_unavailable")
        self.assertIn("install_model.md", res.data["error"]["message"])

        record = Prediction.objects.get()
        self.assertEqual(record.status, Prediction.Status.MODEL_UNAVAILABLE)
        self.assertEqual(record.farmer, self.user)
        self.assertEqual(record.crop_hint, "tomato")
        # Honest history: no fabricated diagnosis on an un-analysed attempt.
        self.assertEqual(record.disease_name, "")
        self.assertIsNone(record.confidence)
        self.assertEqual(record.raw_result["looked_for"],
                         ["disease_model.pt", "disease_model.joblib", "disease_model.h5"])

    def test_model_available_is_false_when_artifacts_absent(self):
        with tempfile.TemporaryDirectory(prefix="agrisathi-empty-model-dir-") as empty:
            with mock.patch.object(disease_predictor, "get_model_dir",
                                   return_value=Path(empty)):
                self.assertFalse(disease_predictor.model_available())
                with self.assertRaises(disease_predictor.DiseaseModelUnavailable):
                    disease_predictor.load_adapter()

    # --- storage is private + ok path ----------------------------------------
    def test_valid_upload_is_stored_under_disease_images_and_exposes_no_public_url(self):
        with mock.patch.object(disease_predictor, "model_available", return_value=True), \
             mock.patch.object(disease_predictor, "predict", return_value=dict(FAKE_OUTCOME)):
            res = self.client.post(PREDICT_URL, {"image": upload_image()}, format="multipart")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["success"])
        self.assertEqual(res.data["disease_name"], "Tomato late blight")

        record = Prediction.objects.get(pk=res.data["id"])
        self.assertEqual(record.status, Prediction.Status.OK)
        self.assertEqual(record.disease_name, "Tomato late blight")
        self.assertEqual(record.confidence, Decimal("0.87234"))
        self.assertTrue(record.image.name.startswith("disease_images/"))
        stored = self.media_root / record.image.name
        self.assertTrue(stored.is_file(), f"{stored} was not written")

        history = self.client.get(HISTORY_URL).data["results"][0]
        self.assertNotIn("image", history)
        self.assertNotIn("url", str(history).lower())
        self.assertEqual(history["image_name"], Path(record.image.name).name)

    def test_corrupt_photo_is_stored_with_invalid_image_status(self):
        content = image_bytes()[:40]  # PNG magic + truncated payload
        res = self.client.post(PREDICT_URL, {"image": upload_image(content=content)},
                               format="multipart")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data["error"]["code"], "invalid_image")
        record = Prediction.objects.get()
        self.assertEqual(record.status, Prediction.Status.INVALID_IMAGE)
        self.assertEqual(record.disease_name, "")

    # --- history scoping / pagination ----------------------------------------
    def _make(self, farmer, **kwargs):
        defaults = {
            "image": upload_image(), "status": Prediction.Status.OK,
            "disease_name": "Tomato early blight", "confidence": Decimal("0.61"),
        }
        defaults.update(kwargs)
        return Prediction.objects.create(farmer=farmer, **defaults)

    def test_history_is_scoped_to_owner(self):
        self._make(self.user, disease_name="Mine")
        self._make(self.other, disease_name="Theirs")
        res = self.client.get(HISTORY_URL)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual([row["disease_name"] for row in res.data["results"]], ["Mine"])

    def test_history_pagination_and_filters(self):
        for index in range(5):
            self._make(self.user, disease_name=f"Disease {index}",
                       status=Prediction.Status.OK if index % 2 else Prediction.Status.MODEL_UNAVAILABLE)
        res = self.client.get(HISTORY_URL, {"page_size": 2})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data["results"]), 2)
        self.assertEqual(res.data["count"], 5)
        self.assertIsNotNone(res.data["next"])

        res = self.client.get(HISTORY_URL, {"status": "model_unavailable"})
        self.assertEqual(res.data["count"], 3)

        res = self.client.get(HISTORY_URL, {"search": "Disease 4"})
        self.assertEqual([row["disease_name"] for row in res.data["results"]], ["Disease 4"])


class DiseaseRealModelTests(TestCase):
    """Exercises the trained TorchScript artifact end-to-end; skipped if it is absent.

    A synthetic leaf-coloured image is enough here: the point is that a real artifact
    loads, returns a full softmax over the 38-class catalog, gets ranked and persisted
    - not that a flat colour field-diagnoses a disease.
    """

    def setUp(self):
        self.media_root = Path(tempfile.mkdtemp(prefix="agrisathi-disease-real-"))
        self._override = override_settings(MEDIA_ROOT=str(self.media_root))
        self._override.enable()
        self.addCleanup(self._override.disable)
        disease_predictor.invalidate_cache()
        self.addCleanup(disease_predictor.invalidate_cache)
        self.user = User.objects.create_user("nisha", "n@example.com", "StrongPass!234")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_real_artifact_predicts_a_catalog_class(self):
        if not TORCH_MODEL_PRESENT:
            self.skipTest("disease model artifact missing - run: python manage.py "
                          "train_disease_model --framework torch")
        res = self.client.post(PREDICT_URL, {"image": upload_image(size=(224, 224))},
                               format="multipart")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["success"])

        meta = json.loads(_META_ARTIFACT.read_text(encoding="utf-8"))
        self.assertEqual(res.data["model_file"], disease_predictor.PT_FILENAME)
        self.assertGreaterEqual(float(meta["val_accuracy"]), 0.5)

        results = res.data["results"]
        self.assertEqual(len(results), 3)
        confidences = [row["confidence"] for row in results]
        self.assertEqual(confidences, sorted(confidences, reverse=True))
        self.assertTrue(all(0.0 <= c <= 1.0 for c in confidences))
        for row in results:
            self.assertIn(row["label"], label_catalog.LABEL_IDS)
        self.assertEqual(results[0]["label"], res.data["label"])
        coverage = label_catalog.validate_label_set(
            list(disease_predictor.load_adapter().label_ids))
        self.assertEqual(coverage["model_classes"], meta["num_classes"])
        self.assertEqual(coverage["unmapped_model_labels"], [])
        self.assertEqual(Prediction.objects.filter(farmer=self.user).count(), 1)

    def test_predictor_adapter_is_torch_and_covers_the_catalog(self):
        if not TORCH_MODEL_PRESENT:
            self.skipTest("disease model artifact missing - run: python manage.py "
                          "train_disease_model --framework torch")
        self.assertTrue(disease_predictor.model_available())
        adapter = disease_predictor.load_adapter()
        self.assertEqual(adapter.kind, "torch")
        self.assertEqual(adapter.layout, "channels_first")
        coverage = label_catalog.validate_label_set(list(adapter.label_ids))
        self.assertEqual(coverage["unmapped_model_labels"], [])


class PreprocessorTests(TestCase):
    def test_verify_accepts_real_png_and_rejects_renamed_text(self):
        meta = preprocessor.verify_image(image_bytes(), filename="leaf.png")
        self.assertEqual(meta["format"], "PNG")
        with self.assertRaises(preprocessor.ImageValidationError):
            preprocessor.verify_image(b"hello world", filename="leaf.png")

    def test_preprocess_resizes_to_224x224_rgb(self):
        array, meta = preprocessor.preprocess_image(image_bytes(size=(300, 120)), filename="leaf.jpg")
        self.assertEqual(array.shape, (224, 224, 3))
        self.assertEqual(str(array.dtype), "uint8")
        self.assertEqual(meta["width"], 300)
        self.assertEqual(meta["model_input"], {"width": 224, "height": 224, "channels": 3})

    def test_array_for_framework_shapes(self):
        array, _ = preprocessor.preprocess_image(image_bytes())
        last = preprocessor.array_for_framework(array, layout="channels_last")
        first = preprocessor.array_for_framework(array, layout="channels_first")
        self.assertEqual(last.shape, (1, 224, 224, 3))
        self.assertEqual(first.shape, (1, 3, 224, 224))
        self.assertLessEqual(float(last.max()), 1.0)


class LabelCatalogTests(TestCase):
    def test_catalog_has_38_plantvillage_classes(self):
        from ai_engine.disease_detection import labels

        self.assertEqual(len(labels.LABELS), labels.NUM_CLASSES)
        self.assertEqual(labels.NUM_CLASSES, 38)
        self.assertEqual(len(set(labels.LABEL_IDS)), 38)
        self.assertTrue(labels.is_known_label("Tomato___Late_blight"))
        self.assertFalse(labels.is_known_label("Wheat___Rust"))
        self.assertEqual(labels.pretty_name("Tomato___Late_blight"), "Tomato late blight")
        self.assertTrue(labels.is_healthy("Corn___healthy"))
        self.assertEqual(len(labels.labels_for_crop("tomato")), 10)

    def test_plantvillage_corn_folders_map_to_catalog_ids(self):
        from ai_engine.disease_detection import labels

        self.assertEqual(
            labels.canonical_id("Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot"),
            "Corn___Cercospora_leaf_spot Gray_leaf_mold")
        self.assertEqual(labels.canonical_id("Corn_(maize)___Common_rust_"),
                         "Corn___Common_rust")
        self.assertEqual(labels.canonical_id("Corn_(maize)___Northern_Leaf_Blight"),
                         "Corn___Northern_Leaf_Blight")
        self.assertEqual(labels.canonical_id("Corn_(maize)___healthy"), "Corn___healthy")
        # A canonical id passes through unchanged; an unknown crop returns None.
        self.assertEqual(labels.canonical_id("Tomato___Late_blight"), "Tomato___Late_blight")
        self.assertIsNone(labels.canonical_id("Wheat___Rust"))
