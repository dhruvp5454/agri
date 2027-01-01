from datetime import date

from django.db.models import Avg, Count, Max, Q
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from core.exceptions import api_error_response
from core.permissions import IsEquipmentProvider, IsFarmer, IsOwner
from equipment import services
from equipment.models import Booking, Equipment, EquipmentReview, MaintenanceRecord
from equipment.serializers import (
    BookingSerializer,
    EquipmentReviewSerializer,
    EquipmentSerializer,
    MaintenanceRecordSerializer,
)
from notifications.services import notify

EQUIPMENT_ORDERING = {"rental_price_per_day", "created_at", "name", "available_from"}


class EquipmentViewSet(viewsets.ModelViewSet):
    """Equipment catalogue. List/retrieve PUBLIC; mutations owner-only."""

    serializer_class = EquipmentSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve", "availability"):
            return [AllowAny()]
        if self.action in ("update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsOwner()]
        return [IsAuthenticated(), IsEquipmentProvider()]

    def get_queryset(self):
        params = self.request.query_params
        qs = Equipment.objects.select_related("owner").annotate(
            review_average=Avg("reviews__rating"),
            review_total=Count("reviews", distinct=True),
            last_service_on=Max("maintenance_records__performed_on"),
        )
        category = params.get("category")
        if category:
            qs = qs.filter(category=category)
        state = params.get("state")
        if state:
            qs = qs.filter(state__iexact=state)
        status_param = params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        location = params.get("location")
        if location:
            qs = qs.filter(location__icontains=location)
        search = params.get("search")
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(description__icontains=search))
        qs = qs.annotate(_upcoming_count=Count(
            "bookings", filter=Q(bookings__status=Booking.Status.APPROVED,
                                 bookings__end_date__gte=self._today())))
        ordering = params.get("ordering", "")
        for token in ordering.split(","):
            if token.lstrip("-") in EQUIPMENT_ORDERING:
                return qs.order_by(token)
        return qs.order_by("-created_at")

    @staticmethod
    def _today():
        from django.utils import timezone
        return timezone.localdate()

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["get"])
    def availability(self, request, pk=None):
        """Published busy windows and, when from/to are given, a real availability check.

        Only date ranges are exposed - who rented the machine is private.
        """
        equipment = self.get_object()
        today = timezone.localdate()
        booked = equipment.bookings.filter(
            status=Booking.Status.APPROVED, end_date__gte=today,
        ).order_by("start_date").values("start_date", "end_date")

        start_raw = (request.query_params.get("from") or "").strip()
        end_raw = (request.query_params.get("to") or "").strip()
        if bool(start_raw) != bool(end_raw):
            return api_error_response(
                "incomplete_window", "Send both from and to, or neither.", status_code=400)
        if start_raw and end_raw:
            try:
                start = date.fromisoformat(start_raw)
                end = date.fromisoformat(end_raw)
            except ValueError:
                return api_error_response(
                    "invalid_date", "Use ISO dates (YYYY-MM-DD).", status_code=400)
            if end < start:
                return api_error_response(
                    "invalid_window", "The end date is before the start date.",
                    status_code=400)
            if start < today:
                return api_error_response(
                    "past_window", "Choose a window that starts today or later.",
                    status_code=400)
            overlap = equipment.bookings.filter(
                status=Booking.Status.APPROVED,
                start_date__lte=end, end_date__gte=start,
            ).exists()
            outside = bool(
                (equipment.available_from and start < equipment.available_from)
                or (equipment.available_to and end > equipment.available_to)
            )
            available = (
                not overlap
                and not outside
                and equipment.status == Equipment.Status.AVAILABLE
            )
            reason = None
            if equipment.status != Equipment.Status.AVAILABLE:
                reason = "This machine is marked under maintenance."
            elif overlap:
                reason = "Another approved booking covers part of that window."
            elif outside:
                reason = "That window falls outside the published availability dates."
            return Response({
                "equipment": equipment.pk,
                "available": available,
                "reason": reason,
                "requested": {"start_date": start, "end_date": end},
                "booked_windows": list(booked),
            })

        return Response({
            "equipment": equipment.pk,
            "name": equipment.name,
            "available_from": equipment.available_from,
            "available_to": equipment.available_to,
            "status": equipment.status,
            "booked_windows": list(booked),
        })


class BookingViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                     mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Renters request; the equipment owner approves/rejects/completes;
    the renter cancels. Approval enforces non-overlap of confirmed bookings."""

    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        # Booking a machine is a farmer action; the provider on the other side of the
        # row must still be able to list and decide it, so reads stay role-neutral.
        if self.action == "create":
            return [IsAuthenticated(), IsFarmer()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        qs = Booking.objects.filter(
            Q(renter=user) | Q(equipment__owner=user)
        ).select_related("equipment", "equipment__owner", "renter")
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        equipment_param = self.request.query_params.get("equipment")
        if equipment_param:
            qs = qs.filter(equipment_id=equipment_param)
        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        booking = services.create_booking(
            equipment_id=serializer.validated_data["equipment"].pk,
            renter=request.user,
            start_date=serializer.validated_data["start_date"],
            end_date=serializer.validated_data["end_date"],
            message=serializer.validated_data.get("message", ""),
        )
        return Response(BookingSerializer(booking).data, status=201)

    def _run(self, request, func):
        booking = func(self.get_object().pk, request.user)
        return Response(BookingSerializer(booking).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._run(request, services.approve_booking)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._run(request, services.reject_booking)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._run(request, services.cancel_booking)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        return self._run(request, services.complete_booking)


class MaintenanceRecordViewSet(viewsets.ModelViewSet):
    """Service history for the provider's own machines."""

    serializer_class = MaintenanceRecordSerializer
    permission_classes = [IsAuthenticated, IsEquipmentProvider]

    def get_queryset(self):
        qs = MaintenanceRecord.objects.filter(
            equipment__owner=self.request.user).select_related("equipment")
        if self.request.query_params.get("equipment"):
            qs = qs.filter(equipment_id=self.request.query_params["equipment"])
        return qs

    @action(detail=False, methods=["get"], url_path="summary")
    def summary(self, request):
        qs = self.get_queryset()
        total_cost = sum((row.cost or 0) for row in qs)
        return Response({
            "count": qs.count(),
            "completed": qs.filter(completed=True).count(),
            "planned": qs.filter(completed=False).count(),
            "total_cost": total_cost,
        })


class EquipmentReviewViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                             mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Reviews for completed rentals; the provider may answer one."""

    serializer_class = EquipmentReviewSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = EquipmentReview.objects.select_related(
            "equipment", "renter", "owner", "booking")
        params = self.request.query_params
        if params.get("equipment"):
            qs = qs.filter(equipment_id=params["equipment"])
        if params.get("mine") in ("1", "true", "yes"):
            qs = qs.filter(owner=self.request.user)
        if params.get("role") == "renter":
            qs = qs.filter(renter=self.request.user)
        return qs

    def perform_create(self, serializer):
        review = serializer.save()
        notify(
            review.owner,
            title=f"New {review.rating}-star equipment review",
            message=f"{review.renter.username} reviewed {review.equipment.name}.",
            category="equipment",
            link="/provider",
        )

    @action(detail=True, methods=["post"])
    def reply(self, request, pk=None):
        review = self.get_object()
        if review.owner_id != request.user.id:
            return api_error_response(
                "not_your_review", "Only the machine's owner can reply.",
                status_code=403)
        text = (request.data.get("reply") or "").strip()
        if not text:
            return api_error_response(
                "reply_required", "Write a reply before sending.", status_code=400)
        review.provider_reply = text[:2000]
        review.save(update_fields=["provider_reply", "updated_at"])
        return Response(EquipmentReviewSerializer(review, context={"request": request}).data)
