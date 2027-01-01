from io import BytesIO
import shutil
import tempfile
from unittest import mock

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from ai_engine.assistant import provider

from farmer_requests.models import (
    ContactInquiry,
    CropReliefClaim,
    InfrastructureRequest,
    SubsidyApplication,
)

TEMP_MEDIA = tempfile.mkdtemp(prefix="agrisathi_test_media_")


def _test_image(name="sample.png", color=(40, 140, 60)):
    buf = BytesIO()
    Image.new("RGB", (12, 12), color=color).save(buf, format="PNG")
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type="image/png")


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class FarmerRequestsApiTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)
    def setUp(self):
        self.farmer = User.objects.create_user(username="kisan1", password="Pass!12345")
        self.other = User.objects.create_user(username="kisan2", password="Pass!12345")

    def test_subsidy_application_anonymous_and_scoped_lookup(self):
        doc = SimpleUploadedFile("land.pdf", b"%PDF-1.4\ntest", content_type="application/pdf")
        res = self.client.post(
            "/api/v1/intake/subsidies/",
            {
                "subsidy_id": "sub-kusum",
                "subsidy_title": "PM-KUSUM Solar Pump",
                "authority": "MNRE",
                "sanctioned_amount": "₹2,70,000",
                "applicant_name": "Ramesh Patel",
                "aadhaar_number": "1234 5678 9012",
                "land_area": "3.5 Acres",
                "supporting_document": doc,
                "declaration_accepted": "true",
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        ref = res.data["reference_code"]
        self.assertTrue(ref.startswith("APP-SUB-2026-"))
        self.assertTrue(SubsidyApplication.objects.filter(reference_code=ref).exists())

        # Unauthenticated list without codes returns nothing (no cross-farmer leak)
        anon_all = self.client.get("/api/v1/intake/subsidies/")
        self.assertEqual(anon_all.status_code, status.HTTP_200_OK)
        self.assertEqual(len(anon_all.data["results"]), 0)

        # Unauthenticated list with reference code returns that row
        anon_mine = self.client.get(f"/api/v1/intake/subsidies/?codes={ref}")
        self.assertEqual(len(anon_mine.data["results"]), 1)
        self.assertEqual(anon_mine.data["results"][0]["reference_code"], ref)

    def test_crop_relief_multipart_photo_upload_and_validation(self):
        photo1 = _test_image("damage1.png")
        photo2 = _test_image("damage2.png")
        res = self.client.post(
            "/api/v1/intake/crop-relief/",
            {
                "crop_name": "Cotton",
                "incident_date": "2026-10-25",
                "damage_cause": "hailstorm",
                "damage_cause_label": "Severe Hailstorm",
                "total_acres": "4.0",
                "damaged_acres": "3.5",
                "damage_percentage": "85",
                "description": "Hail snapped cotton bolls.",
                "estimated_market_loss": "119000",
                "govt_compensation_estimate": "47250",
                "insurance_claim_estimate": "113050",
                "photos": [photo1, photo2],
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(res.data["photos"]), 2)
        claim = CropReliefClaim.objects.get(reference_code=res.data["reference_code"])
        self.assertEqual(claim.photos.count(), 2)

        # Invalid acreage validation
        bad = self.client.post(
            "/api/v1/intake/crop-relief/",
            {
                "crop_name": "Wheat",
                "incident_date": "2026-10-25",
                "damage_cause": "flood",
                "total_acres": "2.0",
                "damaged_acres": "5.0",
                "damage_percentage": "60",
            },
            format="json",
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

    def test_infrastructure_requests_for_well_irrigation_and_cold_storage(self):
        self.client.force_authenticate(user=self.farmer)
        for req_type, prefix in (
            ("well", "WELL-KUVO-"),
            ("irrigation", "IRR-BOOK-"),
            ("cold_room", "COLD-BLD-"),
            ("cold_storage_booking", "CS-DEP-"),
        ):
            res = self.client.post(
                "/api/v1/intake/infrastructure/",
                {
                    "request_type": req_type,
                    "farmer_name": "Ramesh Patel",
                    "phone": "+91 98765 43210",
                    "location": "Anand, Gujarat",
                    "summary": f"Sample {req_type} request",
                    "estimated_cost": "125000.00",
                    "details": {"test": True},
                },
                format="json",
            )
            self.assertEqual(res.status_code, status.HTTP_201_CREATED)
            self.assertTrue(res.data["reference_code"].startswith(prefix))

        self.assertEqual(InfrastructureRequest.objects.filter(farmer=self.farmer).count(), 4)

        # Other user cannot see first user's requests
        self.client.force_authenticate(user=self.other)
        other_list = self.client.get("/api/v1/intake/infrastructure/")
        self.assertEqual(len(other_list.data["results"]), 0)

    def test_contact_message_with_photo_and_callback(self):
        photo = _test_image("leaf.png")
        msg_res = self.client.post(
            "/api/v1/intake/contact/",
            {
                "inquiry_type": "message",
                "full_name": "Amit Solanki",
                "mobile": "9876543210",
                "village": "Rajkot",
                "category": "Crop advice",
                "message": "Yellow spots on groundnut leaves.",
                "photo": photo,
            },
            format="multipart",
        )
        self.assertEqual(msg_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(msg_res.data["reference_code"].startswith("TKT-"))
        self.assertIsNotNone(msg_res.data["photo_url"])

        cb_res = self.client.post(
            "/api/v1/intake/contact/",
            {
                "inquiry_type": "callback",
                "mobile": "9876543211",
            },
            format="json",
        )
        self.assertEqual(cb_res.status_code, status.HTTP_201_CREATED)
        self.assertTrue(cb_res.data["reference_code"].startswith("CB-"))
        self.assertEqual(ContactInquiry.objects.count(), 2)

    def test_public_assistant_multilingual_offline_and_ai_modes(self):
        cache.clear()
        with mock.patch.object(provider, "is_configured", return_value=False):
            # Gujarati mandi price query mentioning crops should resolve to mandi_prices, not cotton_pest
            gu_price = self.client.post(
                "/api/v1/intake/assistant/",
                {"message": "આજના કપાસ અને ઘઉં ના ભાવ", "language": "gu"},
                format="json",
            )
            self.assertEqual(gu_price.status_code, status.HTTP_200_OK)
            self.assertEqual(gu_price.data["topic_id"], "mandi_prices")
            self.assertEqual(gu_price.data["mode"], "fallback")
            self.assertIn("APMC", gu_price.data["reply"])

            # Romanized Gujarati fertilizer query
            gu_roman = self.client.post(
                "/api/v1/intake/assistant/",
                {"message": "kapas ma khatar ketlu nakhvu", "language": "gu"},
                format="json",
            )
            self.assertEqual(gu_roman.status_code, status.HTTP_200_OK)
            self.assertEqual(gu_roman.data["topic_id"], "fertilizer_npk")

            # Hindi query auto-detected and answered in Hindi
            hi_res = self.client.post(
                "/api/v1/intake/assistant/",
                {"message": "किसान क्रेडिट कार्ड लोन ब्याज दर क्या है", "language": "en"},
                format="json",
            )
            self.assertEqual(hi_res.status_code, status.HTTP_200_OK)
            self.assertEqual(hi_res.data["topic_id"], "loan_kcc")
            self.assertEqual(hi_res.data["language"], "hi")

            # Unknown query returns polite helpful prompt rather than an error
            unknown = self.client.post(
                "/api/v1/intake/assistant/",
                {"message": "xyzzy random question", "language": "en"},
                format="json",
            )
            self.assertEqual(unknown.status_code, status.HTTP_200_OK)
            self.assertEqual(unknown.data["topic_id"], "")

        # Live AI provider path and graceful degradation when provider fails
        with (
            mock.patch.object(provider, "is_configured", return_value=True),
            mock.patch.object(provider, "chat", return_value="Live AI farming advice") as chat_mock,
        ):
            ai_res = self.client.post(
                "/api/v1/intake/assistant/",
                {
                    "message": "Should I sow groundnut next week?",
                    "language": "en",
                    "history": [{"role": "user", "content": "Hello"}],
                },
                format="json",
            )
            self.assertEqual(ai_res.status_code, status.HTTP_200_OK)
            self.assertEqual(ai_res.data["mode"], "ai")
            self.assertEqual(ai_res.data["reply"], "Live AI farming advice")
            chat_mock.assert_called_once()

        with (
            mock.patch.object(provider, "is_configured", return_value=True),
            mock.patch.object(provider, "chat", side_effect=provider.AssistantProviderError("Timeout")),
        ):
            degraded = self.client.post(
                "/api/v1/intake/assistant/",
                {"message": "Drip irrigation subsidy details", "language": "en"},
                format="json",
            )
            self.assertEqual(degraded.status_code, status.HTTP_200_OK)
            self.assertTrue(degraded.data["upstream_fallback"])
            self.assertEqual(degraded.data["topic_id"], "irrigation")
