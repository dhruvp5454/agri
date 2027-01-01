from django.db import models

from core.models import TimeStampedModel

#: Appended to every seeded scheme description; shown to farmers next to the record.
DESCRIPTION_DISCLAIMER = "Confirm eligibility with the official authority."


class Scheme(TimeStampedModel):
    """A verified government scheme record.

    Content is curated by staff from official sources; the API is public for reading so
    that farmers can browse schemes without an account.
    """

    class Category(models.TextChoices):
        CREDIT = "credit", "Credit"
        SUBSIDY = "subsidy", "Subsidy"
        INSURANCE = "insurance", "Insurance"
        INCOME_SUPPORT = "income_support", "Income support"
        MARKETING = "marketing", "Marketing"
        IRRIGATION = "irrigation", "Irrigation"
        SOIL = "soil", "Soil"
        OTHER = "other", "Other"

    name = models.CharField(max_length=200)
    short_code = models.CharField(max_length=30, blank=True)
    ministry = models.CharField(max_length=200, blank=True)
    category = models.CharField(
        max_length=20, choices=Category.choices, default=Category.OTHER
    )
    description = models.TextField(
        help_text=f"Must end with: {DESCRIPTION_DISCLAIMER}"
    )
    eligibility = models.TextField(blank=True)
    benefits = models.TextField(blank=True)
    required_documents = models.TextField(blank=True)
    application_steps = models.TextField(blank=True)
    official_url = models.URLField(max_length=500)
    source_verified_on = models.DateField(
        help_text="Date the content was last checked against the official source."
    )
    state_scope = models.CharField(
        max_length=255,
        default="all",
        help_text="'all' for all-India schemes, otherwise comma-separated state names.",
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "scheme"
        verbose_name_plural = "schemes"
        indexes = [
            models.Index(fields=["category", "is_active"]),
            models.Index(fields=["name"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["name"], name="unique_scheme_name", violation_error_message="This scheme is already listed."
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.get_category_display()})"

    @property
    def states(self):
        """List of state names this scheme is scoped to ([] means all India)."""
        if self.state_scope.strip().lower() in ("", "all", "all india", "india"):
            return []
        return [s.strip() for s in self.state_scope.split(",") if s.strip()]

    @property
    def is_all_india(self):
        return not self.states
