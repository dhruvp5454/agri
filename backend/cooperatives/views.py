"""Cooperative workspace API.

Four viewsets, and the access rule for each one is enforced here in Django rather than
left to the client:

* societies - readable by anyone (basics + approved-member count only), created only by an
  account holding the FPO / Cooperative Manager workspace, edited or deleted only by the
  manager of that society or an AgriSathi administrator (the mutation queryset literally
  does not contain anybody else's rows, so a foreign id is a 404);
* memberships - a farmer sees their own requests, a manager sees the requests made to the
  societies they run, an administrator sees all of them;
* bulk purchases - visible to the people inside the society (its manager plus its approved
  members) and to administrators;
* bulk sales - the offers a society puts in front of outside buyers, so `open` and
  `reserved` rows are public and nothing else is.

Writes that change a society's data go through `cooperatives/services.py`, which re-reads
the society and proves the caller runs it before touching a row.
"""
from django.db.models import Count, Q
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from accounts.services import is_platform_admin
from cooperatives import services
from cooperatives.models import (BulkPurchaseRequest, BulkSaleListing, Cooperative,
                                 CooperativeMember)
from cooperatives.serializers import (BulkPurchaseRequestSerializer, BulkSaleListingSerializer,
                                      CooperativeMemberSerializer, CooperativeSerializer)
from core.permissions import IsCooperativeManager

#: Only these actions are narrowed to the caller's own societies; reads stay as described.
MANAGED_WRITE_ACTIONS = {"update", "partial_update", "destroy"}
SOCIETY_ORDERING = {"created_at", "name", "district", "state"}
SALE_ORDERING = {"created_at", "available_from", "price_per_quintal", "quantity_tonnes",
                 "crop_name"}
TRADE_ORDERING = {"created_at", "needed_by", "quantity", "budget", "status"}


def _text(value):
    return (value or "").strip()


def _body_note(request):
    """A decision note or a join message; a bodyless POST is still legal."""
    body = request.data if isinstance(request.data, dict) else {}
    return _text(str(body.get("note", "")))


def _body_status(request):
    body = request.data if isinstance(request.data, dict) else {}
    return _text(str(body.get("status", "")))


def _multi_status(queryset, raw):
    """`?status=open,quoted` - unknown values simply match no row rather than 500ing."""
    wanted = [part for part in raw.split(",") if part]
    return queryset.filter(status__in=wanted) if wanted else queryset


def _apply_cooperative_filter(queryset, params):
    cooperative = _text(params.get("cooperative", ""))
    if cooperative.isdigit():
        return queryset.filter(cooperative_id=int(cooperative))
    return queryset


def _ordering(queryset, params, allowed, default):
    for token in _text(params.get("ordering", "")).split(","):
        if token.lstrip("-") in allowed:
            return queryset.order_by(token)
    return queryset.order_by(*default)


def _approved_membership_of(user):
    """Q object matching rows whose society has this user as an approved member."""
    return Q(cooperative__memberships__farmer=user,
             cooperative__memberships__status=CooperativeMember.Status.APPROVED)


class CooperativeViewSet(viewsets.ModelViewSet):
    """Societies: public basics, manager-only writes, manager-only member roster."""

    serializer_class = CooperativeSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action in MANAGED_WRITE_ACTIONS:
            # `get_queryset` narrows this to societies the caller manages (admins see all),
            # which is the object-level check - no field hiding involved.
            return [IsAuthenticated()]
        if self.action == "create":
            return [IsAuthenticated(), IsCooperativeManager()]
        if self.action == "join":
            return [IsAuthenticated()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = (Cooperative.objects.select_related("manager")
              .annotate(_approved_member_count=Count(
                  "memberships",
                  filter=Q(memberships__status=CooperativeMember.Status.APPROVED))))
        if self.action in MANAGED_WRITE_ACTIONS and not is_platform_admin(user):
            qs = qs.filter(manager=user)
        state = _text(params.get("state", ""))
        if state:
            qs = qs.filter(state__iexact=state)
        district = _text(params.get("district", ""))
        if district:
            qs = qs.filter(district__iexact=district)
        search = _text(params.get("search", ""))
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(about__icontains=search))
        return _ordering(qs, params, SOCIETY_ORDERING, ["-created_at"])

    def perform_create(self, serializer):
        serializer.save(manager=self.request.user)

    @action(detail=True, methods=["post"], url_path="join")
    def join(self, request, pk=None):
        """Ask this society for membership; the manager decides, never the caller."""
        society = self.get_object()
        membership = services.request_membership(
            cooperative_id=society.pk, farmer=request.user, note=_body_note(request)
        )
        return Response(CooperativeMemberSerializer(membership).data, status=201)

    @action(detail=True, methods=["get"], permission_classes=[IsAuthenticated],
            url_path="members")
    def members(self, request, pk=None):
        """The society's approved members, with the day each one was approved."""
        society = self.get_object()
        if not (society.manager_id == request.user.pk or is_platform_admin(request.user)):
            raise PermissionDenied(
                f"Only the manager of {society.name}, or an AgriSathi administrator, may "
                f"read its member list."
            )
        queryset = (CooperativeMember.objects
                    .filter(cooperative=society, status=CooperativeMember.Status.APPROVED)
                    .select_related("farmer", "cooperative")
                    .order_by("joined_on", "id"))
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(
                CooperativeMemberSerializer(page, many=True).data)
        return Response(CooperativeMemberSerializer(queryset, many=True).data)


class MembershipViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                        mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Join requests, read from both sides of the same row.

    Not a full ModelViewSet on purpose: a farmer cannot edit or delete their way into a
    society. A `pending` row moves only through approve / reject, and a member may leave.
    """

    serializer_class = CooperativeMemberSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = CooperativeMember.objects.select_related("farmer", "cooperative",
                                                      "cooperative__manager")
        if not is_platform_admin(user):
            # Own requests as a farmer, plus every request made to a society they run.
            qs = qs.filter(Q(farmer=user) | Q(cooperative__manager=user))
        qs = _multi_status(qs, _text(params.get("status", "")))
        qs = _apply_cooperative_filter(qs, params)
        return qs.order_by("-created_at")

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = services.request_membership(
            cooperative_id=serializer.validated_data["cooperative"].pk,
            farmer=request.user,
            note=serializer.validated_data.get("note", ""),
        )
        return Response(self.get_serializer(membership).data, status=201)

    def _decide(self, request, approve):
        membership = services.decide_membership(
            membership_id=self.get_object().pk, manager=request.user,
            approve=approve, note=_body_note(request),
        )
        return Response(self.get_serializer(membership).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._decide(request, True)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._decide(request, False)

    @action(detail=True, methods=["post"])
    def leave(self, request, pk=None):
        """The member withdraws or resigns; their society's manager may record it too."""
        membership = services.leave_membership(membership_id=self.get_object().pk,
                                               actor=request.user)
        return Response(self.get_serializer(membership).data)


class BulkPurchaseViewSet(mixins.ListModelMixin, mixins.CreateModelMixin,
                          mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Input asks raised inside a society, for its manager and its approved members."""

    serializer_class = BulkPurchaseRequestSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action == "create":
            # The workspace gate proves the role; `services.create_bulk_purchase` then
            # proves the caller runs *that particular* society.
            return [IsAuthenticated(), IsCooperativeManager()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = BulkPurchaseRequest.objects.select_related("cooperative", "created_by")
        if not is_platform_admin(user):
            qs = qs.filter(Q(cooperative__manager=user) | _approved_membership_of(user)
                           ).distinct()
        qs = _multi_status(qs, _text(params.get("status", "")))
        qs = _apply_cooperative_filter(qs, params)
        input_type = _text(params.get("input_type", ""))
        if input_type:
            qs = qs.filter(input_type=input_type)
        return _ordering(qs, params, TRADE_ORDERING, ["-created_at"])

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        society = serializer.validated_data.pop("cooperative")
        purchase = services.create_bulk_purchase(cooperative_id=society.pk, user=request.user,
                                                 **serializer.validated_data)
        return Response(self.get_serializer(purchase).data, status=201)

    def _move(self, request, *, status=None):
        purchase_id = self.get_object().pk
        if status is None:
            purchase = services.close_bulk_purchase(purchase_id=purchase_id,
                                                    user=request.user)
        else:
            purchase = services.mark_bulk_purchase(purchase_id=purchase_id,
                                                   user=request.user, status=status)
        return Response(self.get_serializer(purchase).data)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        return self._move(request)

    @action(detail=True, methods=["post"])
    def mark(self, request, pk=None):
        """`quoted` once suppliers answer, `cancelled` if the ask is off, `closed` at end."""
        return self._move(request, status=_body_status(request))


class BulkSaleListingViewSet(mixins.CreateModelMixin, viewsets.ReadOnlyModelViewSet):
    """Bulk offers a buyer can browse. Public while open or reserved, never otherwise."""

    serializer_class = BulkSaleListingSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action == "create":
            return [IsAuthenticated(), IsCooperativeManager()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = BulkSaleListing.objects.select_related("cooperative", "created_by")
        visible = Q(status__in=services.LISTED)
        if is_platform_admin(user):
            pass  # administrators audit every status, including closed and sold.
        elif not (user and user.is_authenticated):
            qs = qs.filter(visible)
        else:
            inside = Q(cooperative__manager=user) | _approved_membership_of(user)
            # Anyone else still sees the society's live offers - a closed row never does.
            qs = qs.filter(visible | inside).distinct()
        state = _text(params.get("state", ""))
        if state:
            qs = qs.filter(cooperative__state__iexact=state)
        crop = _text(params.get("crop", ""))
        if crop:
            qs = qs.filter(crop_name__icontains=crop)
        qs = _multi_status(qs, _text(params.get("status", "")))
        return _ordering(qs, params, SALE_ORDERING, ["-created_at"])

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cooperative = serializer.validated_data.pop("cooperative")
        sale = services.create_bulk_sale(cooperative_id=cooperative.pk, user=request.user,
                                        **serializer.validated_data)
        return Response(self.get_serializer(sale).data, status=201)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def mark(self, request, pk=None):
        """open -> reserved -> sold, open -> closed, reserved -> open releases it again."""
        sale = services.mark_bulk_sale(sale_id=self.get_object().pk, user=request.user,
                                       status=_body_status(request))
        return Response(self.get_serializer(sale).data)
