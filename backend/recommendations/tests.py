"""Tests for the AI crop recommendation API (Feature 5)."""
import json
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from farms.models import Farm
from recommendations.models import CropRecommendation
from recommendations.services import recommend

PREDICT_URL = "/api/v1/recommendations/predict/"
HISTORY_URL = "/api/v1/recommendations/"

VALID_INPUT = {
    "N": 90, "P": 110, "K": 50, "temperature": 24.5,
    "humidity": 90, "ph": 6.4, "rainfall": 110,
}

ARTIFACTS_PRESENT = (Path(settings.CROP_MODEL_DIR) / "crop_model.joblib").is_file()
MODEL_META = (
    json.loads((Path(settings.CROP_MODEL_DIR) / "model_meta.json").read_text(encoding="utf-8"))
    if ARTIFACTS_PRESENT else {}
)


def make_client(username="rama"):
    user = User.objects.create_user(username, f"{username}@example.com", "StrongPass!234")
    client = APIClient()
    client.force_authenticate(user)
    return client, user


class CropPredictAuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_predict_requires_authentication(self):
        res = self.client.post(PREDICT_URL, VALID_INPUT, format="json")
        self.assertEqual(res.status_code, 401)

    def test_history_requires_authentication(self):
        res = self.client.get(HISTORY_URL)
        self.assertEqual(res.status_code, 401)


class CropPredictValidationTests(TestCase):
    def setUp(self):
        self.client, self.user = make_client()

    def test_rejects_out_of_range_values(self):
        payload = dict(VALID_INPUT, N=250, ph=15.5, rainfall=900)
        res = self.client.post(PREDICT_URL, payload, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertFalse(res.data["success"])
        for field in ("N", "ph", "rainfall"):
            self.assertIn(field, res.data["error"]["errors"])

    def test_rejects_missing_feature(self):
        payload = {k: v for k, v in VALID_INPUT.items() if k != "K"}
        res = self.client.post(PREDICT_URL, payload, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("K", res.data["error"]["errors"])

    def test_rejects_non_numeric_feature(self):
        res = self.client.post(PREDICT_URL, dict(VALID_INPUT, humidity="wet"), format="json")
        self.assertEqual(res.status_code, 400)

    def test_rejects_negative_temperature_below_limit(self):
        res = self.client.post(PREDICT_URL, dict(VALID_INPUT, temperature=-20), format="json")
        self.assertEqual(res.status_code, 400)

    def test_cannot_predict_for_another_farmers_farm(self):
        other = User.objects.create_user("sita", "s@example.com", "StrongPass!234")
        their_farm = Farm.objects.create(owner=other, name="Their field", location="Surat", area=2)
        res = self.client.post(PREDICT_URL, dict(VALID_INPUT, farm=their_farm.id), format="json")
        self.assertEqual(res.status_code, 400, res.data)


class CropPredictModelAvailabilityTests(TestCase):
    def setUp(self):
        self.client, self.user = make_client("karan")

    def test_returns_503_when_model_not_trained(self):
        with mock.patch("ai_engine.crop_recommendation.predictor.model_available", return_value=False):
            res = self.client.post(PREDICT_URL, VALID_INPUT, format="json")
        self.assertEqual(res.status_code, 503)
        self.assertFalse(res.data["success"])
        self.assertEqual(res.data["error"]["code"], "service_unavailable")
        self.assertIn("train_crop_model", res.data["error"]["message"])
        self.assertEqual(CropRecommendation.objects.count(), 0)

    def test_service_layer_raises_service_unavailable_without_model(self):
        from core.exceptions import ServiceUnavailableError

        with mock.patch("ai_engine.crop_recommendation.predictor.model_available", return_value=False):
            with self.assertRaises(ServiceUnavailableError):
                recommend(farmer=self.user, features=VALID_INPUT)


class CropPredictPersistenceTests(TestCase):
    def setUp(self):
        self.client, self.user = make_client("vijay")
        self.farm = Farm.objects.create(owner=self.user, name="Low field", location="Anand", area=4)

    @mock.patch("ai_engine.crop_recommendation.predictor.model_available", return_value=True)
    @mock.patch("ai_engine.crop_recommendation.predictor.predict_top")
    def test_history_row_persisted_with_inputs_and_result(self, predict_top, _available):
        predict_top.return_value = {
            "results": [{"crop": "tomato", "confidence": 0.61},
                        {"crop": "potato", "confidence": 0.22},
                        {"crop": "maize", "confidence": 0.07}],
            "recommendation": "tomato",
            "confidence": 0.61,
            "model_version": "crop-rf-test",
            "model_accuracy": 0.99,
            "probabilities": {"tomato": 0.61},
        }
        res = self.client.post(PREDICT_URL, dict(VALID_INPUT, farm=self.farm.id), format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["success"])
        self.assertEqual(res.data["recommendation"], "tomato")
        self.assertEqual(len(res.data["results"]), 3)

        record = CropRecommendation.objects.get(pk=res.data["id"])
        self.assertEqual(record.farmer, self.user)
        self.assertEqual(record.farm, self.farm)
        self.assertEqual(record.recommended_crop, "tomato")
        self.assertEqual(record.model_version, "crop-rf-test")
        self.assertEqual(record.nitrogen, Decimal("90.00"))
        self.assertEqual(record.soil_ph, Decimal("6.40"))
        self.assertEqual(record.inputs["rainfall"], 110.0)
        self.assertEqual(record.top_recommendations[0]["crop"], "tomato")

    def test_history_list_scoped_to_owner(self):
        CropRecommendation.objects.create(
            farmer=self.user, recommended_crop="rice", nitrogen=Decimal("40"),
            phosphorus=Decimal("45"), potassium=Decimal("45"), temperature=Decimal("26"),
            humidity=Decimal("85"), soil_ph=Decimal("6.0"), rainfall=Decimal("210"),
        )
        other = User.objects.create_user("gopal", "g@example.com", "StrongPass!234")
        CropRecommendation.objects.create(
            farmer=other, recommended_crop="cotton", nitrogen=Decimal("110"),
            phosphorus=Decimal("12"), potassium=Decimal("20"), temperature=Decimal("27"),
            humidity=Decimal("80"), soil_ph=Decimal("7.0"), rainfall=Decimal("80"),
        )
        res = self.client.get(HISTORY_URL)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["recommended_crop"], "rice")

    def test_history_filters_and_pagination_shape(self):
        for crop in ("rice", "maize", "tomato"):
            CropRecommendation.objects.create(
                farmer=self.user, recommended_crop=crop, nitrogen=Decimal("50"),
                phosphorus=Decimal("50"), potassium=Decimal("50"), temperature=Decimal("25"),
                humidity=Decimal("80"), soil_ph=Decimal("6.5"), rainfall=Decimal("120"),
            )
        res = self.client.get(HISTORY_URL, {"crop": "maize"})
        self.assertEqual([r["recommended_crop"] for r in res.data["results"]], ["maize"])

        res = self.client.get(HISTORY_URL, {"page_size": 2})
        self.assertEqual(len(res.data["results"]), 2)
        self.assertIn("count", res.data)
        self.assertIsNotNone(res.data["next"])

    def test_features_exposed_under_model_names_in_history(self):
        CropRecommendation.objects.create(
            farmer=self.user, recommended_crop="rice", nitrogen=Decimal("40"),
            phosphorus=Decimal("45"), potassium=Decimal("45"), temperature=Decimal("26.5"),
            humidity=Decimal("85"), soil_ph=Decimal("6.0"), rainfall=Decimal("210"),
        )
        row = self.client.get(HISTORY_URL).data["results"][0]
        self.assertEqual(row["N"], "40.00")
        self.assertEqual(row["ph"], "6.00")
        self.assertEqual(row["temperature"], "26.50")


class CropRealModelTests(TestCase):
    """Exercises the trained artifacts end-to-end; skipped if training has not run."""

    def setUp(self):
        self.client, self.user = make_client("aarav")

    def test_predict_returns_real_probabilities_when_model_present(self):
        if not ARTIFACTS_PRESENT:
            self.skipTest("crop model artifacts missing - run: python manage.py train_crop_model")
        rice_like = {"N": 45, "P": 47, "K": 47, "temperature": 26,
                     "humidity": 84, "ph": 5.4, "rainfall": 235}
        res = self.client.post(PREDICT_URL, rice_like, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        results = res.data["results"]
        self.assertEqual(len(results), 3)
        confidences = [row["confidence"] for row in results]
        self.assertTrue(all(0.0 <= c <= 1.0 for c in confidences))
        self.assertEqual(confidences, sorted(confidences, reverse=True))
        self.assertAlmostEqual(sum(confidences), 1.0, delta=0.5)  # top-3 of a 22-class softmax
        self.assertEqual(results[0]["crop"], res.data["recommendation"])
        self.assertEqual(res.data["model_version"], MODEL_META["model_version"])
        self.assertEqual(CropRecommendation.objects.filter(farmer=self.user).count(), 1)

    def test_predict_on_real_grapes_row_suggests_grapes(self):
        if not ARTIFACTS_PRESENT:
            self.skipTest("crop model artifacts missing - run: python manage.py train_crop_model")
        # A genuine row from the training dataset (grapes), so the expectation is a
        # real agronomic match and not a hand-tuned input.
        grapes_row = {"N": 24.0, "P": 130.0, "K": 195.0, "temperature": 30.0,
                      "humidity": 81.54, "ph": 6.11, "rainfall": 67.13}
        res = self.client.post(PREDICT_URL, grapes_row, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["recommendation"], "grapes")
