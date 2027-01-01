from django.contrib import admin

from recommendations.models import CropRecommendation


@admin.register(CropRecommendation)
class CropRecommendationAdmin(admin.ModelAdmin):
    list_display = ["id", "recommended_crop", "farmer", "farm", "model_version",
                    "temperature", "humidity", "rainfall", "created_at"]
    list_filter = ["recommended_crop", "model_version"]
    search_fields = ["farmer__username", "recommended_crop", "farm__name"]
    readonly_fields = ["created_at", "updated_at", "inputs", "top_recommendations"]
