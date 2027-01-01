from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import TimeStampedModel


class CropRecommendation(TimeStampedModel):
    """One stored AI crop recommendation (the farmer's prediction history).

    The seven agronomic inputs are kept as typed DecimalFields so they stay
    queryable/validatable in the database, and `inputs` keeps the exact raw
    snapshot the model was called with (auditing + retraining).
    """

    farmer = models.ForeignKey(
        "auth.User", on_delete=models.CASCADE, related_name="crop_recommendations"
    )
    farm = models.ForeignKey(
        "farms.Farm", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="crop_recommendations",
        help_text="Optional farm the prediction was made for.",
    )

    # --- the 7 model features, in FEATURE_ORDER (N,P,K,temperature,humidity,ph,rainfall)
    nitrogen = models.DecimalField(
        max_digits=8, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(200)],
        verbose_name="Nitrogen (kg/ha)",
    )
    phosphorus = models.DecimalField(
        max_digits=8, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(200)],
        verbose_name="Phosphorus (kg/ha)",
    )
    potassium = models.DecimalField(
        max_digits=8, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(250)],
        verbose_name="Potassium (kg/ha)",
    )
    temperature = models.DecimalField(
        max_digits=6, decimal_places=2, validators=[MinValueValidator(-5), MaxValueValidator(60)],
        verbose_name="Temperature (C)",
    )
    humidity = models.DecimalField(
        max_digits=6, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(100)],
        verbose_name="Humidity (%)",
    )
    soil_ph = models.DecimalField(
        max_digits=5, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(14)],
        verbose_name="Soil pH",
    )
    rainfall = models.DecimalField(
        max_digits=8, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(500)],
        verbose_name="Rainfall (mm)",
    )

    #: Raw feature snapshot as submitted to the predictor, e.g. {"N": 90.0, ...}.
    inputs = models.JSONField(default=dict, blank=True)
    #: Probability list the model returned, e.g. [{"crop": "rice", "confidence": 0.81}, ...].
    top_recommendations = models.JSONField(default=list, blank=True)

    recommended_crop = models.CharField(max_length=60)
    model_version = models.CharField(max_length=60, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["farmer", "created_at"]),
            models.Index(fields=["recommended_crop"]),
        ]

    def __str__(self):
        return f"{self.recommended_crop} for {self.farmer.username} ({self.created_at:%Y-%m-%d})"
