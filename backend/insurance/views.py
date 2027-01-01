"""Crop insurance API.

Two access rules, both enforced here in Django rather than trusted from React:

* the workspace gate - every insurance endpoint (reads and writes) needs the Farmer workspace,
  or administrator oversight. An account without it is refused 403 `workspace_not_granted`;
* ownership - a farmer's queryset only ever holds their own rows, so somebody else's policy or
  claim id is a 404 (never a 403 that would confirm the row exists). Administrators see all.

The claim's status machine, the farmer-versus-administrator split, evidence rules and every
notification live in `insurance/services.py`; these views just read the body, call the service
and re-serialise the row it returns. Who-may-act is re-checked on the locked row there, so no
endpoint can be talked into an illegal move from the request body.
"""
from django.db.models import Count, Q
from rest_framework import mixins, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Role
from accounts.services import has_role, is_platform_admin
from core.exceptions import api_error_response
from insurance import services
from insurance.models import (ClaimDocument, InsuranceClaim, InsurancePolicy,
                              renewal_window_end)
from insurance.serializers import (ClaimDocumentSerializer, ClaimEventSerializer,
                                   InsuranceClaimSerializer, InsurancePolicySerializer)


def _text(value):
    return (value or "").strip()


def _field(request, key):
    getter = getattr(request.data, "get", None)
    return getter(key) if callable(getter) else None


def _multi(queryset, field, raw):
    """`?status=draft,submitted` - an unknown value matches no row rather than raising."""
    wanted = [part for part in (raw or "").split(",") if part]
    return queryset.filter(**{f"{field}__in": wanted}) if wanted else queryset


class FarmerWorkspace(BasePermission):
    """Read or write gate for insurance: the Farmer workspace, or administrator oversight.

    DRF instantiates permissions with no arguments, so the check is done in `has_permission`
    against the request user, not from a constructor.
    """

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if is_platform_admin(user):
            return True
        if has_role(user, Role.FARMER):
            return True
        self.message = ("The Farmer workspace is not enabled on your account, so you cannot "
                        "track crop insurance here. An administrator may open insurance "
                        "records for oversight.")
        return False


class WorkspaceGateMixin:
    """Turn a workspace-gate denial into the envelope every AgriSathi client expects.

    A service-level `PermissionDenied` (the farmer-versus-admin split) keeps its own message
    and a plain 403; only the collection gate maps to `workspace_not_granted`.
    """

    def permission_denied(self, request, message=None, code=None):
        if request.authenticators and not request.successful_authenticator:
            from rest_framework.exceptions import NotAuthenticated
            raise NotAuthenticated()
        exc = PermissionDenied(detail=message, code=code)
        exc.agri_workspace_denied = True
        raise exc

    def handle_exception(self, exc):
        if getattr(exc, "agri_workspace_denied", False):
            return api_error_response(
                "workspace_not_granted", str(exc.detail),
                status_code=exc.status_code,
            )
        return super().handle_exception(exc)


class InsurancePolicyViewSet(WorkspaceGateMixin, viewsets.ModelViewSet):
    """A farmer's own crop-insurance policies; an administrator reads all of them."""

    serializer_class = InsurancePolicySerializer
    permission_classes = [IsAuthenticated, FarmerWorkspace]
    http_method_names = ["get", "post", "patch", "put", "delete", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = (InsurancePolicy.objects.select_related("farmer", "farm")
              .annotate(_claim_count=Count("claims")))
        if not is_platform_admin(user):
            qs = qs.filter(farmer=user)
        qs = _multi(qs, "status", params.get("status"))
        cover = _text(params.get("cover_type", ""))
        if cover:
            qs = qs.filter(cover_type=cover)
        farm = _text(params.get("farm", ""))
        if farm.isdigit():
            qs = qs.filter(farm_id=int(farm))
        if _text(params.get("renewal_due", "")).lower() in ("1", "true"):
            from django.utils import timezone
            qs = qs.exclude(status=InsurancePolicy.Status.CLOSED).filter(
                end_date__lte=renewal_window_end(),
                end_date__gte=timezone.localdate())
        search = _text(params.get("search", ""))
        if search:
            qs = qs.filter(Q(policy_number__icontains=search) | Q(scheme_name__icontains=search)
                           | Q(insurer_name__icontains=search) | Q(crop_name__icontains=search))
        return qs.order_by("-end_date", "-created_at", "id")


    def perform_destroy(self, instance):
        """Delete through the service, so the owner-or-admin gate runs on the locked row."""
        services.delete_policy(instance.pk, self.request.user)


class ClaimDocumentViewSet(WorkspaceGateMixin, mixins.ListModelMixin,
                           mixins.RetrieveModelMixin, mixins.DestroyModelMixin,
                           viewsets.GenericViewSet):
    """Evidence files. Listing/reading is scoped to the claim's owner; delete is uploader-or-admin.

    Upload happens through the nested `claims/{id}/documents/` action, which knows the claim.
    """

    serializer_class = ClaimDocumentSerializer
    permission_classes = [IsAuthenticated, FarmerWorkspace]
    http_method_names = ["get", "delete", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        qs = ClaimDocument.objects.select_related("claim", "uploaded_by")
        if not is_platform_admin(user):
            qs = qs.filter(claim__farmer=user)
        claim = _text(self.request.query_params.get("claim", ""))
        if claim.isdigit():
            qs = qs.filter(claim_id=int(claim))
        return qs.order_by("created_at", "id")

    def perform_destroy(self, instance):
        """Delete through the service, so the uploader check runs on the locked row."""
        services.delete_document(instance.pk, self.request.user)


class InsuranceClaimViewSet(WorkspaceGateMixin, viewsets.ModelViewSet):
    """A claim's life: file it (draft), edit the draft, then walk the status machine."""

    serializer_class = InsuranceClaimSerializer
    permission_classes = [IsAuthenticated, FarmerWorkspace]
    # A filed claim is not a normal PUT-edit target: only a draft may be patched, and every
    # status move goes through the named actions below. Full `PUT` is left off so a client
    # cannot resend `status` and wipe the rest of the row.
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = (InsuranceClaim.objects.select_related("policy", "farmer")
              .annotate(_document_count=Count("documents")))
        if not is_platform_admin(user):
            qs = qs.filter(farmer=user)
        qs = _multi(qs, "status", params.get("status"))
        if _text(params.get("open", "")).lower() in ("1", "true"):
            qs = qs.filter(status__in=services.OPEN_CLAIM_STATUSES)
        policy = _text(params.get("policy", ""))
        if policy.isdigit():
            qs = qs.filter(policy_id=int(policy))
        loss = _text(params.get("loss_type", ""))
        if loss:
            qs = qs.filter(loss_type=loss)
        return qs.order_by("-created_at", "id")

    def _act(self, request, func, **extra):
        claim = func(self.get_object().pk, request.user, **extra)
        return Response(InsuranceClaimSerializer(
            claim, context=self.get_serializer_context()).data)

    def perform_destroy(self, instance):
        """Only a draft may be removed, and only by its owner (or an admin) - enforced here."""
        services.delete_claim(instance.pk, self.request.user)

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        """draft -> submitted, by the claim's farmer (an admin may file on request)."""
        return self._act(request, services.submit_claim)

    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        """draft|submitted -> withdrawn, with the farmer's reason optional."""
        return self._act(request, services.withdraw_claim, note=_text(_field(request, "note")))

    @action(detail=True, methods=["post"], url_path="request-review")
    def request_review(self, request, pk=None):
        """submitted -> under_review. Administrator only: logs that the insurer has begun."""
        return self._act(request, services.request_review, note=_text(_field(request, "note")))

    @action(detail=True, methods=["post"])
    def settle(self, request, pk=None):
        """under_review -> settled. Admin only, and needs a settled amount greater than zero."""
        return self._act(request, services.settle_claim,
                         settlement_amount=_field(request, "settlement_amount"),
                         note=_text(_field(request, "note")))

    @action(detail=True, methods=["post"])
    def decline(self, request, pk=None):
        """under_review -> declined. Admin only, and needs the insurer's reason."""
        return self._act(request, services.decline_claim, note=_text(_field(request, "note")))

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        """settled|declined -> closed. Administrator only; the record of a decided claim."""
        return self._act(request, services.close_claim, note=_text(_field(request, "note")))

    @action(detail=True, methods=["get", "post"], url_path="documents")
    def documents(self, request, pk=None):
        """The claim's evidence list, and the multipart upload endpoint."""
        claim = self.get_object()
        if request.method == "POST":
            document = services.add_document(
                claim_id=claim.pk, actor=request.user,
                file=_field(request, "file"), label=_text(_field(request, "label")),
            )
            return Response(ClaimDocumentSerializer(
                document, context=self.get_serializer_context()).data, status=201)
        queryset = claim.documents.select_related("uploaded_by").order_by("created_at", "id")
        page = self.paginate_queryset(queryset)
        serializer = ClaimDocumentSerializer(page if page is not None else queryset, many=True,
                                             context=self.get_serializer_context())
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="timeline")
    def timeline(self, request, pk=None):
        """GET claims/{id}/timeline/ - the claim's audit trail, oldest event first."""
        claim = self.get_object()
        events = claim.events.select_related("actor").order_by("created_at", "id")
        return Response(ClaimEventSerializer(events, many=True).data)


class InsuranceSummaryView(WorkspaceGateMixin, APIView):
    """GET /api/v1/insurance/summary/ - the caller's own aggregates.

    Counts are honest zeros over real rows; the settled value and the average days-to-decision
    are `null` with a `reason` when there is nothing to sum or average over - never a guess.
    """

    permission_classes = [IsAuthenticated, FarmerWorkspace]

    def get(self, request):
        return Response({"success": True, **services.build_summary(request.user)})
