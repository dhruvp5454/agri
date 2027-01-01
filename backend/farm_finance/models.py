"""Farm Finance (Feature 17) - single cash ledger for each farmer.

Model:
    Transaction  a signed-by-type money movement (income / expense) attached to
                 an optional farm and optional crop.

Accounting / anti-double-counting rule (important for analytics):
    Analytics (Feature 18) reads ONLY Transaction rows from this app. It never
    scans `orders.Order` (or any other app's tables). When an Order completes,
    the farmer must record the proceeds himself as a `crop_sale` income
    Transaction; until he does, that money is honestly absent from the
    analytics. This keeps one ledger, one truth, and no double counting.

API:
    /api/v1/finance/transactions/  - farmer-scoped CRUD with filters
                                       (type, category, farm, crop,
                                       date_from/date_to), search, ordering
                                       and pagination.
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from core.models import TimeStampedModel


class Transaction(TimeStampedModel):
    """One ledger line. Amount is ALWAYS strictly positive; the sign used in
    reports/analytics comes from `type` (income adds, expense subtracts)."""

    class Type(models.TextChoices):
        INCOME = "income", "Income"
        EXPENSE = "expense", "Expense"

    # Category sets are validated against the chosen type in clean()/serializer.
    INCOME_CATEGORIES = {
        "crop_sale": "Crop Sale",
        "other_income": "Other Income",
    }
    EXPENSE_CATEGORIES = {
        "seed": "Seed",
        "fertilizer": "Fertilizer",
        "labor": "Labor",
        "equipment": "Equipment",
        "irrigation": "Irrigation",
        "transport": "Transport",
        "rent": "Rent",
        "other": "Other",
    }
    CATEGORY_CHOICES = [
        ("income", "Income", list(INCOME_CATEGORIES.items())),
        ("expense", "Expense", list(EXPENSE_CATEGORIES.items())),
    ]

    farmer = models.ForeignKey(
        get_user_model(), on_delete=models.CASCADE, related_name="transactions")
    farm = models.ForeignKey(
        "farms.Farm", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="transactions")
    crop = models.ForeignKey(
        "crops.Crop", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="transactions")
    type = models.CharField(max_length=7, choices=Type.choices)
    category = models.CharField(max_length=12)
    amount = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Strictly positive; the direction of money is given by `type`.",
    )
    date = models.DateField(default=timezone.localdate)
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-date", "-created_at"]
        indexes = [
            models.Index(fields=["farmer", "date"], name="txn_farmer_date_idx"),
            models.Index(fields=["farm", "type"], name="txn_farm_type_idx"),
        ]

    def __str__(self):
        return f"{self.get_type_display()} {self.amount} on {self.date}"

    def clean(self):
        super().clean()
        if self.amount is not None and self.amount <= 0:
            raise ValidationError({"amount": "Amount must be strictly positive."})
        if self.type and self.category:
            allowed = self._categories_for(self.type)
            if self.category not in allowed:
                raise ValidationError({
                    "category": f"'{self.category}' is not a valid category for type '{self.type}'."})
        if self.date:
            today = timezone.localdate()
            if self.date > today + timedelta(days=366):
                raise ValidationError({"date": "Date cannot be more than one year in the future."})

    @classmethod
    def _categories_for(cls, type_value):
        if type_value == cls.Type.INCOME:
            return set(cls.INCOME_CATEGORIES)
        if type_value == cls.Type.EXPENSE:
            return set(cls.EXPENSE_CATEGORIES)
        return set()
