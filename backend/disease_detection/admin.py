from django.contrib import admin

from disease_detection.models import Prediction


@admin.register(Prediction)
class PredictionAdmin(admin.ModelAdmin):
    list_display = ["id", "disease_name", "status", "crop_hint", "confidence",
                    "farmer", "created_at"]
    list_filter = ["status", "crop_hint"]
    search_fields = ["farmer__username", "disease_name", "crop_hint"]
    readonly_fields = ["created_at", "updated_at", "raw_result"]
