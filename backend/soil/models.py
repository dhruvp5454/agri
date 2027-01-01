from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import TimeStampedModel


class SoilTest(TimeStampedModel):
    """A soil health test record per farm/lab with server-side range validation.

    Rating thresholds (documented in `soil.services.SOIL_RANGES`):
      pH        low(acidic) <5.5 | medium 5.5-7.5 | high(alkaline) >7.5
      Nitrogen  ppm  <40 low | 40-100 medium | >100 high (available N proxy)
      Phosphorus ppm <10 low | 10-25 medium | >25 high
      Potassium ppm  <100 low | 100-280 medium | >280 high
      Organic C %    <0.5 low | 0.5-0.75 medium | >0.75 high
      Sulphur ppm    <10 low | 10-20 medium | >20 high
      Zinc ppm       <0.6 low | 0.6-1.0 medium | >1.0 high
      Iron ppm       <2.5 low | 2.5-4.5 medium | >4.5 high
      EC dS/m        <2 non-saline | 2-4 moderate | >4 high salinity
    """

    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="soil_tests")
    farm = models.ForeignKey("farms.Farm", on_delete=models.CASCADE, related_name="soil_tests")
    test_date = models.DateField()
    ph = models.DecimalField(
        max_digits=4, decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(14)])
    nitrogen = models.DecimalField(
        max_digits=7, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(500)],
        help_text="Available nitrogen, ppm.")
    phosphorus = models.DecimalField(
        max_digits=7, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(500)],
        help_text="Available phosphorus (P2O5), ppm.")
    potassium = models.DecimalField(
        max_digits=7, decimal_places=2, validators=[MinValueValidator(0), MaxValueValidator(500)],
        help_text="Available potassium (K2O), ppm.")
    organic_carbon = models.DecimalField(
        max_digits=4, decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(20)],
        help_text="Organic carbon, %.")
    sulfur = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(500)], help_text="Available sulphur, ppm.")
    zinc = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(500)], help_text="Available zinc, ppm.")
    iron = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(500)], help_text="Available iron, ppm.")
    ec = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(10)],
        help_text="Electrical conductivity (salinity), dS/m.")
    lab_name = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-test_date", "-created_at"]
        indexes = [models.Index(fields=["farmer", "farm", "-test_date"])]

    def __str__(self):
        return f"Soil test {self.pk} @ {self.farm.name} ({self.test_date})"
