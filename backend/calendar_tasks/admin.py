from django.contrib import admin

from calendar_tasks.models import FarmTask


@admin.register(FarmTask)
class FarmTaskAdmin(admin.ModelAdmin):
    list_display = ("title", "farmer", "farm", "task_type", "due_date", "priority",
                    "status", "completed_at")
    list_filter = ("status", "task_type", "priority")
    search_fields = ("title", "farmer__username", "farm__name")
    date_hierarchy = "due_date"
