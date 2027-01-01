"""Reports (Feature 22 backend) - live CSV/PDF report generation.

Reports are generated LIVE from the requesting farmer's own data on every
call, and every generation is audited as a ReportRun. Permission scoping is
enforced in views (farmer-scoped) so a report NEVER contains another user's
rows. Analytics/financial numbers come from the single farm_finance ledger
(see analytics/services.py accounting rules) - reports do not scan orders.

Every generated file includes a header block with: report name, generated_at,
farmer username and the period label, so exports are self-describing.
"""
import json

from django.conf import settings
from django.db import models


class ReportRun(models.Model):
    """Audit trail: one row per report the farmer generated."""

    class ReportType(models.TextChoices):
        FARM_SUMMARY = "farm_summary", "Farm Summary"
        FINANCIAL = "financial", "Financial Ledger"
        CROP_PERFORMANCE = "crop_performance", "Crop Performance"

    class Format(models.TextChoices):
        CSV = "csv", "CSV"
        PDF = "PDF"

    farmer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="report_runs")
    report_type = models.CharField(max_length=20, choices=ReportType.choices)
    params = models.JSONField(default=dict, blank=True)
    format = models.CharField(max_length=3, choices=Format.choices)
    row_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["farmer", "created_at"], name="reporun_farmer_created_idx")]

    def __str__(self):
        return f"{self.report_type} ({self.format}) by {self.farmer.username} @ {self.created_at:%Y-%m-%d}"
