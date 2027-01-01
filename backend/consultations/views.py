from accounts.models import Role
from accounts.services import is_platform_admin
from django.db.models import Q
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from consultations.models import ConsultationRequest, ExpertAvailability, ExpertProfile
from consultations.serializers import (
    ConsultationRequestSerializer,
    ExpertAvailabilitySerializer,
    ExpertProfileSerializer,
)
from consultations.services import notify_farmer_of_change, notify_request_received
from core.permissions import IsAdminRole, IsExpert, IsFarmer


class ExpertProfileView(APIView):
    """The signed-in expert's own directory profile; created empty on first read."""

    permission_classes = [IsAuthenticated, IsExpert]

    def get_object(self, request):
        profile, _ = ExpertProfile.objects.get_or_create(user=request.user)
        return profile

    def get(self, request):
        return Response(ExpertProfileSerializer(self.get_object(request)).data)

    def patch(self, request):
        serializer = ExpertProfileSerializer(
            self.get_object(request), data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ExpertDirectoryViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Farmers browse verified experts and the windows they keep open."""

    serializer_class = ExpertProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = (
            ExpertProfile.objects
            .select_related("user")
            .prefetch_related("user__expert_availability")
            .filter(
                user__is_active=True,
                user__role_grants__role=Role.EXPERT,
                user__role_grants__is_approved=True,
            )
        )
        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(headline__icontains=search)
                | Q(expertise__icontains=search)
                | Q(bio__icontains=search)
                | Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
            )
        available = self.request.query_params.get("available", "").strip()
        if available.lower() in ("1", "true", "yes"):
            queryset = queryset.filter(is_accepting_requests=True)
        return queryset.distinct().order_by("user__username")


class ExpertAvailabilityViewSet(viewsets.ModelViewSet):
    """An expert's own weekly windows. Every row is scoped to the requester."""

    serializer_class = ExpertAvailabilitySerializer
    permission_classes = [IsAuthenticated, IsExpert]

    def get_queryset(self):
        return ExpertAvailability.objects.filter(expert=self.request.user)

    def perform_create(self, serializer):
        serializer.save(expert=self.request.user)


class ConsultationRequestViewSet(viewsets.ModelViewSet):
    """Private consultation requests: a farmer sees only their own, staff sees all."""

    serializer_class = ConsultationRequestSerializer
    permission_classes = [IsAuthenticated]

    @property
    def is_staff_request(self):
        user = self.request.user
        return bool(
            user and user.is_authenticated
            and (user.is_staff or is_platform_admin(user))
        )

    def get_queryset(self):
        user = self.request.user
        queryset = ConsultationRequest.objects.select_related("farmer", "assigned_to")
        if not self.is_staff_request:
            queryset = queryset.filter(farmer=user)

        params = self.request.query_params
        state = params.get("status", "").strip()
        if state == "open":
            queryset = queryset.filter(status__in=ConsultationRequest.OPEN_STATUSES)
        elif state:
            queryset = queryset.filter(status__in=[s for s in state.split(",") if s])

        search = params.get("search", "").strip()
        if search:
            queryset = queryset.filter(
                Q(topic__icontains=search) | Q(description__icontains=search)
            )

        date_from = params.get("from", "").strip()
        if date_from:
            queryset = queryset.filter(preferred_date__gte=date_from)
        date_to = params.get("to", "").strip()
        if date_to:
            queryset = queryset.filter(preferred_date__lte=date_to)

        if self.is_staff_request:
            farmer = params.get("farmer", "").strip()
            if farmer.isdigit():
                queryset = queryset.filter(farmer_id=int(farmer))
        return queryset.order_by("-created_at")

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), IsFarmer()]
        return super().get_permissions()

    def perform_create(self, serializer):
        consultation = serializer.save(farmer=self.request.user)
        notify_request_received(consultation)

    def perform_update(self, serializer):
        previous_status = serializer.instance.status
        consultation = serializer.save()
        notify_farmer_of_change(consultation, previous_status, consultation.status)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.status in (
            ConsultationRequest.Status.COMPLETED,
            ConsultationRequest.Status.SCHEDULED,
        ):
            raise ValidationError(
                {
                    "status": (
                        "A scheduled or completed consultation cannot be deleted. "
                        "Cancel it instead, or ask the team to close it."
                    )
                }
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Farmer-initiated cancellation, only while the request is still open."""
        consultation = self.get_object()
        if not consultation.is_open:
            raise ValidationError(
                {
                    "status": (
                        f"This request is already {consultation.status}, so there is nothing "
                        "to cancel."
                    )
                }
            )
        reason = (request.data.get("reason", "") if isinstance(request.data, dict) else "").strip()
        previous_status = consultation.status
        consultation.status = ConsultationRequest.Status.CANCELLED
        if reason and not consultation.farmer_notes:
            consultation.farmer_notes = reason
        consultation.save(update_fields=["status", "farmer_notes", "updated_at"])
        notify_farmer_of_change(consultation, previous_status, consultation.status)
        serializer = self.get_serializer(consultation)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated, IsExpert])
    def queue(self, request):
        """Open requests a verified expert may claim, plus the ones already theirs.

        Deliberately bypasses the farmer-scoped `get_queryset`: an expert is not the
        farmer on these rows, so it reads the model directly instead of the viewset.
        """
        queryset = (
            ConsultationRequest.objects
            .filter(Q(assigned_to__isnull=True) | Q(assigned_to=request.user))
            .filter(status__in=ConsultationRequest.OPEN_STATUSES)
            .select_related("farmer", "assigned_to")
            .order_by("preferred_date", "created_at")
        )
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return Response(self.get_serializer(queryset, many=True).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsExpert])
    def claim(self, request, pk=None):
        """Take ownership of a request so the farmer gets a single accountable answer."""
        consultation = ConsultationRequest.objects.filter(pk=pk).first()
        if consultation is None:
            raise NotFound("No such consultation request.")
        if consultation.status not in ConsultationRequest.OPEN_STATUSES:
            raise ValidationError(
                {"status": f"This request is {consultation.status}, so there is nothing to claim."}
            )
        if consultation.assigned_to_id not in (None, request.user.id):
            raise ValidationError(
                {"assigned_to": "Another expert has already claimed this request."}
            )
        profile = ExpertProfile.objects.filter(user=request.user).first()
        if profile is not None and not profile.has_capacity:
            raise ValidationError(
                {
                    "detail": (
                        "You are not taking new consultations right now. "
                        "Resume requests in your expert profile, or finish an open one first."
                    )
                }
            )
        previous = consultation.status
        consultation.assigned_to = request.user
        consultation.status = ConsultationRequest.Status.ASSIGNED
        consultation.save(update_fields=["assigned_to", "status", "updated_at"])
        notify_farmer_of_change(consultation, previous, consultation.status)
        return Response(self.get_serializer(consultation).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated, IsExpert])
    def respond(self, request, pk=None):
        """Write the guidance the farmer sees, and close or schedule the request."""
        consultation = ConsultationRequest.objects.filter(pk=pk).first()
        if consultation is None:
            raise NotFound("No such consultation request.")
        if not (self.is_staff_request or consultation.assigned_to_id == request.user.id):
            raise PermissionDenied("Claim this request before answering it.")
        feedback = str(request.data.get("feedback", "")).strip()
        if len(feedback) < 20:
            raise ValidationError(
                {"feedback": "Write at least a sentence of guidance - 20 characters minimum."}
            )
        target = str(
            request.data.get("status", ConsultationRequest.Status.COMPLETED)
        ).strip()
        closable = {
            ConsultationRequest.Status.SCHEDULED,
            ConsultationRequest.Status.COMPLETED,
            ConsultationRequest.Status.REJECTED,
        }
        if target not in closable:
            raise ValidationError(
                {"status": f"Choose one of: {', '.join(sorted(closable))}."}
            )
        previous = consultation.status
        consultation.expert_feedback = feedback
        consultation.status = target
        consultation.assigned_to = consultation.assigned_to or request.user
        consultation.save(
            update_fields=["expert_feedback", "status", "assigned_to", "updated_at"]
        )
        notify_farmer_of_change(consultation, previous, consultation.status)
        return Response(self.get_serializer(consultation).data)

    @action(detail=False, methods=["get"], url_path="all", permission_classes=[IsAuthenticated, IsAdminRole])
    def all_requests(self, request):
        """Staff-only queue across every farmer (same filters as the farmer list)."""
        queryset = ConsultationRequest.objects.select_related("farmer")
        state = request.query_params.get("status", "").strip()
        if state == "open":
            queryset = queryset.filter(status__in=ConsultationRequest.OPEN_STATUSES)
        elif state:
            queryset = queryset.filter(status__in=[s for s in state.split(",") if s])
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(Q(topic__icontains=search) | Q(description__icontains=search))
        farmer = request.query_params.get("farmer", "").strip()
        if farmer.isdigit():
            queryset = queryset.filter(farmer_id=int(farmer))
        queryset = queryset.order_by("-created_at")
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
