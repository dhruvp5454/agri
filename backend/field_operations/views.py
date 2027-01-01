"""Field workspace API: visits, observations and follow-ups.

Access is decided here in Django, in two layers:

* the collection is row-scoped - an officer sees the visits they are booked on, the farmer
  named on a visit sees that visit, the owner of a farm sees the observations recorded on
  it, and everybody else simply has no row to find, so a foreign id is a 404 rather than a
  leak or a 403 that tells an attacker the row exists;
* every write additionally needs the Field Officer workspace (or administrator access), and
  the status actions re-check *which* officer may move *this* row inside
  `field_operations/services.py`. A farmer or buyer token can read what it is a party to and
  is refused 403 on everything else.

The action endpoints do nothing but call the service layer, which owns the transition
tables, so `start` / `complete` / `cancel` cannot be talked into an illegal move from the
request body.
"""
from datetime import date

from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from accounts.models import Role
from accounts.services import has_role, is_platform_admin
from field_operations import services
from field_operations.models import CropObservation, FieldVisit, FollowUpTask
from field_operations.serializers import (CropObservationSerializer, FieldVisitSerializer,
                                          FollowUpSerializer)

#: Reads may cross both parties of a row; these writes may not.
OBSERVATION_WRITE_ACTIONS = {"create", "partial_update", "destroy"}
#: The note a caller must give when moving a row to a terminal state.
NOTE_KEYS = ("note", "reason", "message")


def _text(value):
    return (value or "").strip()


def _body_note(request):
    """The decision note for complete/cancel; a bodyless POST is still a valid request."""
    body = request.data if isinstance(request.data, dict) else {}
    for key in NOTE_KEYS:
        if _text(str(body.get(key, ""))):
            return _text(str(body[key]))
    return ""


def _flag(params, key):
    return _text(str(params.get(key, ""))).lower() in ("1", "true", "yes")


def _multi_status(queryset, field, raw):
    """`?status=open,done` - an unknown value simply matches no row rather than raising."""
    wanted = [part for part in raw.split(",") if part]
    return queryset.filter(**{f"{field}__in": wanted}) if wanted else queryset


def _date_between(queryset, field, params):
    """`?date_from=&date_to=` on a date column, inclusive; a junk value filters nothing."""
    for lookup, key in (("gte", "date_from"), ("lte", "date_to")):
        raw = _text(str(params.get(key, "")))
        if not raw:
            continue
        try:
            value = date.fromisoformat(raw)
        except ValueError:
            continue
        queryset = queryset.filter(**{f"{field}__{lookup}": value})
    return queryset


class OfficerOrAdmin(BasePermission):
    """Write gate for the field workspace: an approved field officer, or an administrator.

    `is_platform_admin` is in here because an administrator may stand in for an officer who
    has left; a farmer, buyer or any other workspace is refused with 403 whether or not
    React shows them a button.
    """

    message = ("This action needs the Field Officer workspace. An AgriSathi administrator "
               "may do it in their place.")

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated
                    and (is_platform_admin(user) or has_role(user, Role.FIELD_OFFICER)))


class FieldVisitViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                        mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                        viewsets.GenericViewSet):
    """Booked visits: the officer plans and works them, the farmer may only cancel.

    `PUT` is off the method list because the contract offers a partial re-booking only -
    a full replace would let a client resend `status` and have the rest of the row wiped.
    """

    serializer_class = FieldVisitSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), OfficerOrAdmin()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = (FieldVisit.objects.select_related("officer", "farmer", "farm")
              .annotate(_observation_count=Count("observations")))
        if not is_platform_admin(user):
            qs = qs.filter(Q(officer=user) | Q(farmer=user))
        status_param = _text(str(params.get("status", "")))
        if status_param:
            qs = _multi_status(qs, "status", status_param)
        farm = _text(str(params.get("farm", "")))
        if farm.isdigit():
            qs = qs.filter(farm_id=int(farm))
        # `mine` is the caller's own duty list: the visits they must work when they are an
        # officer, the visits they are being called on for when they are not.
        if _flag(params, "mine"):
            qs = qs.filter(Q(officer=user) if has_role(user, Role.FIELD_OFFICER)
                           else Q(farmer=user))
        qs = _date_between(qs, "scheduled_date", params)
        search = _text(str(params.get("search", "")))
        if search:
            qs = qs.filter(Q(village__icontains=search) | Q(purpose__icontains=search)
                           | Q(farmer__username__icontains=search)
                           | Q(officer__username__icontains=search))
        # Annotating drops the model's Meta ordering, and a paged list without a stable
        # order can show a row twice or skip it.
        return qs.order_by("scheduled_date", "slot", "id")

    def _run(self, request, func, *args):
        visit = func(self.get_object().pk, request.user, *args)
        return Response(FieldVisitSerializer(visit, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        return self._run(request, services.start_visit)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        return self._run(request, services.complete_visit, _body_note(request))

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._run(request, services.cancel_visit, _body_note(request))


class CropObservationViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                             mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                             mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """What the officer saw on a farm. The farm's owner reads it; only the recorder edits it."""

    serializer_class = CropObservationSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_permissions(self):
        if self.action in OBSERVATION_WRITE_ACTIONS:
            return [IsAuthenticated(), OfficerOrAdmin()]
        return super().get_permissions()

    def perform_destroy(self, instance):
        """Withdraw through the service, so the farm's owner hears about it and the recorder
        check runs on the locked row rather than only on the queryset filter."""
        services.delete_observation(instance.pk, self.request.user)

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = (CropObservation.objects.select_related("farm", "farm__owner", "recorded_by",
                                                     "visit"))
        if is_platform_admin(user):
            pass  # administrators audit every reading, including another officer's.
        elif self.action in ("partial_update", "destroy"):
            # A row the caller cannot even see is a 404, so no id can be probed.
            qs = qs.filter(recorded_by=user)
        else:
            qs = qs.filter(Q(recorded_by=user) | Q(farm__owner=user))
        visit = _text(str(params.get("visit", "")))
        if visit.isdigit():
            qs = qs.filter(visit_id=int(visit))
        farm = _text(str(params.get("farm", "")))
        if farm.isdigit():
            qs = qs.filter(farm_id=int(farm))
        severity = _text(str(params.get("severity", "")))
        if severity:
            qs = _multi_status(qs, "severity", severity)
        crop = _text(str(params.get("crop", "")))
        if crop:
            qs = qs.filter(crop__icontains=crop)
        if _flag(params, "follow_up_required"):
            qs = qs.filter(follow_up_required=True)
        qs = _date_between(qs, "observed_on", params)
        return qs.order_by("-observed_on", "-created_at", "id")


class FollowUpViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                      mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                      viewsets.GenericViewSet):
    """Tasks an officer owes a farmer, or a farmer owes their officer."""

    serializer_class = FollowUpSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), OfficerOrAdmin()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = FollowUpTask.objects.select_related("farmer", "farm", "observation",
                                                 "assigned_to")
        if not is_platform_admin(user):
            # The assignee's own list, plus everything owed to the caller as a farmer.
            qs = qs.filter(Q(assigned_to=user) | Q(farmer=user))
        status_param = _text(str(params.get("status", "")))
        if status_param:
            qs = _multi_status(qs, "status", status_param)
        farm = _text(str(params.get("farm", "")))
        if farm.isdigit():
            qs = qs.filter(farm_id=int(farm))
        overdue = _text(str(params.get("overdue", ""))).lower()
        if overdue in ("1", "true", "yes"):
            qs = qs.filter(status__in=services.FOLLOW_UP_UNRESOLVED_STATUSES,
                           due_date__lt=timezone.localdate())
        elif overdue in ("0", "false", "no"):
            # The honest inverse of `is_overdue`: finished, or still in time.
            qs = qs.filter(Q(status__in=[FollowUpTask.Status.DONE,
                                         FollowUpTask.Status.CANCELLED])
                           | Q(due_date__gte=timezone.localdate()))
        if _flag(params, "mine"):
            qs = qs.filter(Q(assigned_to=user) if has_role(user, Role.FIELD_OFFICER)
                           else Q(farmer=user))
        qs = _date_between(qs, "due_date", params)
        return qs.order_by("due_date", "-created_at", "id")

    def _run(self, request, func, *args):
        task = func(self.get_object().pk, request.user, *args)
        return Response(FollowUpSerializer(task, context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        return self._run(request, services.start_follow_up)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        return self._run(request, services.complete_follow_up)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return self._run(request, services.cancel_follow_up, _body_note(request))
