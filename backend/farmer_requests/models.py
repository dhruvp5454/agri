import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import TimeStampedModel


def generate_ref(model_cls, prefix):
    """Generate a unique, collision-free human-readable reference code."""
    while True:
        candidate = f"{prefix}-{uuid.uuid4().hex[:6].upper()}"
        if not model_cls.objects.filter(reference_code=candidate).exists():
            return candidate


class SubsidyApplication(TimeStampedModel):
    """Online subsidy application submitted from the A-to-Z Subsidies Portal."""

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Documents Submitted & Under Verification"
        SURVEY_QUEUED = "survey_queued", "Field Inspection Queued"
        SANCTIONED = "sanctioned", "Sanction Letter Issued"
        DISBURSED = "disbursed", "Subsidy Sanctioned to Bank (DBT)"

    reference_code = models.CharField(max_length=32, unique=True, blank=True)
    farmer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subsidy_applications",
    )
    subsidy_id = models.CharField(max_length=80)
    subsidy_title = models.CharField(max_length=255)
    authority = models.CharField(max_length=255, blank=True)
    sanctioned_amount = models.CharField(max_length=80, blank=True)
    applicant_name = models.CharField(max_length=150)
    aadhaar_number = models.CharField(max_length=32)
    land_area = models.CharField(max_length=120)
    phone = models.CharField(max_length=30, blank=True)
    documents = models.JSONField(default=list, blank=True)
    supporting_document = models.FileField(
        upload_to="subsidy_docs/%Y/%m/",
        null=True,
        blank=True,
    )
    declaration_accepted = models.BooleanField(default=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SUBMITTED,
    )
    step = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(4)],
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["farmer", "-created_at"]),
            models.Index(fields=["reference_code"]),
        ]

    def save(self, *args, **kwargs):
        if not self.reference_code:
            self.reference_code = generate_ref(SubsidyApplication, "APP-SUB-2026")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.reference_code} · {self.subsidy_title}"


class CropReliefClaim(TimeStampedModel):
    """Disaster crop damage relief intimation with field photos."""

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Damage Photos Registered & Nodal Officer Assigned"
        SURVEY_COMPLETED = "survey_completed", "Krishi Adhikari Survey Completed"
        SANCTIONED = "sanctioned", "Relief Sanctioned"
        DISBURSED = "disbursed", "Relief Disbursed to Bank (DBT Done)"

    reference_code = models.CharField(max_length=32, unique=True, blank=True)
    farmer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crop_relief_claims",
    )
    farmer_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    crop_name = models.CharField(max_length=150)
    incident_date = models.DateField()
    damage_cause = models.CharField(max_length=80)
    damage_cause_label = models.CharField(max_length=255, blank=True)
    total_acres = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    damaged_acres = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    damage_percentage = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(100)]
    )
    description = models.TextField(blank=True)
    estimated_market_loss = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    govt_compensation_estimate = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    insurance_claim_estimate = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    private_assistance = models.CharField(
        max_length=255,
        default="Emergency Seed & Agronomy Kit Queued",
    )
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.SUBMITTED,
    )
    step = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(4)],
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["farmer", "-created_at"]),
            models.Index(fields=["reference_code"]),
        ]

    def save(self, *args, **kwargs):
        if not self.reference_code:
            self.reference_code = generate_ref(CropReliefClaim, "RELIEF-2026")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.reference_code} · {self.crop_name}"


class CropReliefPhoto(TimeStampedModel):
    """Photo evidence uploaded for a crop disaster relief claim."""

    claim = models.ForeignKey(
        CropReliefClaim,
        on_delete=models.CASCADE,
        related_name="photos",
    )
    image = models.ImageField(upload_to="crop_relief/%Y/%m/")
    caption = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Photo {self.id} for {self.claim.reference_code}"


class InfrastructureRequest(TimeStampedModel):
    """Survey, quotation, or booking request for well, irrigation, or cold storage."""

    class RequestType(models.TextChoices):
        WELL = "well", "Well Construction (Kuvo) Survey"
        IRRIGATION = "irrigation", "Smart Irrigation Survey"
        COLD_ROOM = "cold_room", "On-Farm Mini Cold Room Blueprint"
        COLD_STORAGE_BOOKING = "cold_storage_booking", "Commercial Cold Storage Booking"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending Review"
        SURVEY_SCHEDULED = "survey_scheduled", "Survey Scheduled"
        QUOTED = "quoted", "Quotation Sent"
        CONFIRMED = "confirmed", "Confirmed"
        COMPLETED = "completed", "Completed"

    PREFIXES = {
        RequestType.WELL: "WELL-KUVO",
        RequestType.IRRIGATION: "IRR-BOOK",
        RequestType.COLD_ROOM: "COLD-BLD",
        RequestType.COLD_STORAGE_BOOKING: "CS-DEP",
    }

    reference_code = models.CharField(max_length=32, unique=True, blank=True)
    farmer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="infrastructure_requests",
    )
    request_type = models.CharField(max_length=24, choices=RequestType.choices)
    farmer_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=30)
    location = models.CharField(max_length=255, blank=True)
    summary = models.CharField(max_length=255)
    estimated_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )
    details = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["farmer", "request_type", "-created_at"]),
            models.Index(fields=["reference_code"]),
        ]

    def save(self, *args, **kwargs):
        if not self.reference_code:
            prefix = self.PREFIXES.get(self.request_type, "REQ")
            self.reference_code = generate_ref(InfrastructureRequest, prefix)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.reference_code} · {self.get_request_type_display()}"


class ContactInquiry(TimeStampedModel):
    """Public contact message (with optional photo) or callback request."""

    class InquiryType(models.TextChoices):
        MESSAGE = "message", "Send a Message"
        CALLBACK = "callback", "Request a Callback"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        RESOLVED = "resolved", "Resolved"

    reference_code = models.CharField(max_length=32, unique=True, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contact_inquiries",
    )
    inquiry_type = models.CharField(
        max_length=16,
        choices=InquiryType.choices,
        default=InquiryType.MESSAGE,
    )
    full_name = models.CharField(max_length=150, blank=True)
    mobile = models.CharField(max_length=30)
    village = models.CharField(max_length=200, blank=True)
    category = models.CharField(max_length=120, blank=True)
    message = models.TextField(blank=True)
    photo = models.ImageField(upload_to="contact_photos/%Y/%m/", null=True, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.NEW,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["inquiry_type", "status", "-created_at"]),
            models.Index(fields=["reference_code"]),
        ]

    def save(self, *args, **kwargs):
        if not self.reference_code:
            prefix = "CB" if self.inquiry_type == self.InquiryType.CALLBACK else "TKT"
            self.reference_code = generate_ref(ContactInquiry, prefix)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.reference_code} · {self.mobile}"
