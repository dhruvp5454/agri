from django.contrib import admin

from farmer_requests.models import (
    ContactInquiry,
    CropReliefClaim,
    CropReliefPhoto,
    InfrastructureRequest,
    SubsidyApplication,
)


@admin.register(SubsidyApplication)
class SubsidyApplicationAdmin(admin.ModelAdmin):
    list_display = ("reference_code", "subsidy_title", "applicant_name", "status", "step", "created_at")
    list_filter = ("status",)
    search_fields = ("reference_code", "applicant_name", "subsidy_title", "phone")


class CropReliefPhotoInline(admin.TabularInline):
    model = CropReliefPhoto
    extra = 0


@admin.register(CropReliefClaim)
class CropReliefClaimAdmin(admin.ModelAdmin):
    list_display = ("reference_code", "crop_name", "damaged_acres", "damage_percentage", "status", "created_at")
    list_filter = ("status", "damage_cause")
    search_fields = ("reference_code", "crop_name", "farmer_name", "phone")
    inlines = [CropReliefPhotoInline]


@admin.register(InfrastructureRequest)
class InfrastructureRequestAdmin(admin.ModelAdmin):
    list_display = ("reference_code", "request_type", "farmer_name", "phone", "estimated_cost", "status", "created_at")
    list_filter = ("request_type", "status")
    search_fields = ("reference_code", "farmer_name", "phone", "location", "summary")


@admin.register(ContactInquiry)
class ContactInquiryAdmin(admin.ModelAdmin):
    list_display = ("reference_code", "inquiry_type", "full_name", "mobile", "category", "status", "created_at")
    list_filter = ("inquiry_type", "status")
    search_fields = ("reference_code", "full_name", "mobile", "village")
