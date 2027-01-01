from django.contrib import admin

from consultations.models import ConsultationRequest, ExpertAvailability, ExpertProfile


@admin.register(ConsultationRequest)
class ConsultationRequestAdmin(admin.ModelAdmin):
    list_display = ["topic", "farmer", "preferred_date", "slot", "status",
                    "assigned_to", "assigned_expert", "contact_preference", "created_at"]
    list_filter = ["status", "slot", "contact_preference"]
    search_fields = ["topic", "description", "farmer__username", "assigned_expert"]
    ordering = ["-created_at"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(ExpertProfile)
class ExpertProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "headline", "years_experience", "is_accepting_requests",
                    "max_open_requests", "updated_at"]
    list_filter = ["is_accepting_requests"]
    search_fields = ["user__username", "user__first_name", "user__last_name",
                     "headline", "expertise"]
    readonly_fields = ["created_at", "updated_at"]


@admin.register(ExpertAvailability)
class ExpertAvailabilityAdmin(admin.ModelAdmin):
    list_display = ["expert", "weekday", "start_time", "end_time", "is_active"]
    list_filter = ["weekday", "is_active"]
    search_fields = ["expert__username"]
    readonly_fields = ["created_at", "updated_at"]
