from django.db import models

from core.models import TimeStampedModel


class Prediction(TimeStampedModel):
    """One photo-analysis attempt in the farmer's disease-detection history.

    `disease_name` / `confidence` are only ever filled with a real result from an
    installed classifier. Attempted-but-unusable calls keep the photo plus an honest
    `status` so support can see what happened - they never store placeholder strings
    like "model_not_installed" in `disease_name`.
    """

    class Status(models.TextChoices):
        OK = "ok", "Analysed"
        MODEL_UNAVAILABLE = "model_unavailable", "No model installed"
        INVALID_IMAGE = "invalid_image", "Image could not be used"

    farmer = models.ForeignKey(
        "auth.User", on_delete=models.CASCADE, related_name="disease_predictions"
    )
    # Stored under MEDIA_ROOT/disease_images/, served only through the authenticated
    # history API (no public URL is exposed by the serializers).
    image = models.FileField(upload_to="disease_images/", max_length=255)
    crop_hint = models.CharField(max_length=80, blank=True)
    disease_name = models.CharField(max_length=140, blank=True)
    confidence = models.DecimalField(
        max_digits=6, decimal_places=5, null=True, blank=True,
        help_text="Softmax probability of the reported class (null when not analysed).",
    )
    raw_result = models.JSONField(
        default=dict, blank=True,
        help_text="Full predictor payload: ranked classes, model file, catalog diff, notes.",
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OK)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["farmer", "created_at"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"{self.disease_name or self.status} ({self.farmer.username})"
