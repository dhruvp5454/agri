from datetime import timedelta

from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from calendar_tasks.models import FarmTask
from calendar_tasks.serializers import FarmTaskSerializer
from core.permissions import IsFarmer, IsOwner


class FarmTaskViewSet(viewsets.ModelViewSet):
    """Farmer-scoped task CRUD, filters, complete action and dashboard."""

    serializer_class = FarmTaskSerializer
    permission_classes = [IsAuthenticated, IsFarmer, IsOwner]

    def get_queryset(self):
        qs = FarmTask.objects.filter(farmer=self.request.user).select_related("farm", "crop")
        params = self.request.query_params
        today = timezone.localdate()

        status_value = params.get("status")
        if status_value == "upcoming":
            qs = qs.exclude(status=FarmTask.Status.COMPLETED).filter(due_date__gte=today)
        elif status_value == "overdue":
            qs = qs.exclude(status=FarmTask.Status.COMPLETED).filter(due_date__lt=today)
        elif status_value == "completed":
            qs = qs.filter(status=FarmTask.Status.COMPLETED)
        elif status_value:
            qs = qs.filter(status=status_value)

        if params.get("farm"):
            qs = qs.filter(farm_id=params["farm"])
        if params.get("crop"):
            qs = qs.filter(crop_id=params["crop"])
        if params.get("task_type"):
            qs = qs.filter(task_type=params["task_type"])
        if params.get("priority"):
            qs = qs.filter(priority=params["priority"])
        search = params.get("search")
        if search:
            qs = qs.filter(title__icontains=search)
        return qs.order_by("due_date", "created_at")

    def perform_create(self, serializer):
        serializer.save(farmer=self.request.user)

    @action(detail=True, methods=["post"], url_path="complete")
    def complete(self, request, pk=None):
        task = self.get_object()
        if task.status != FarmTask.Status.COMPLETED:
            task.status = FarmTask.Status.COMPLETED
            task.completed_at = timezone.now()
            if request.data.get("notes"):
                task.notes = request.data["notes"]
            task.save(update_fields=["status", "completed_at", "notes", "updated_at"])
            self._notify_completed(task)
        return Response(self.get_serializer(task).data)

    @action(detail=False, methods=["get"], url_path="dashboard")
    def dashboard(self, request):
        today = timezone.localdate()
        week_start = today - timedelta(days=today.weekday())
        base = FarmTask.objects.filter(farmer=request.user).select_related("farm", "crop")
        upcoming = base.exclude(status=FarmTask.Status.COMPLETED).filter(
            due_date__gte=today, due_date__lte=today + timedelta(days=7)).order_by("due_date")
        overdue = base.exclude(status=FarmTask.Status.COMPLETED).filter(
            due_date__lt=today).order_by("due_date")
        due_today = base.exclude(status=FarmTask.Status.COMPLETED).filter(due_date=today).count()
        completed_this_week = base.filter(
            status=FarmTask.Status.COMPLETED,
            completed_at__date__gte=week_start,
            completed_at__date__lte=today,
        ).order_by("due_date")
        return Response({
            "upcoming": self.get_serializer(upcoming, many=True).data,
            "overdue": self.get_serializer(overdue, many=True).data,
            "due_today_count": due_today,
            "completed_this_week": self.get_serializer(completed_this_week, many=True).data,
            "week_start": week_start,
            "today": today,
        })

    @staticmethod
    def _notify_completed(task):
        from notifications.services import notify

        notify(
            task.farmer,
            title="Task completed",
            message=f"{task.title} was marked completed.",
            category="task",
        )
