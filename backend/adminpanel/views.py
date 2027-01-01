"""HTTP surface for the administrator control room.

Two conventions keep this consistent with the rest of AgriSathi:

* every response is `{"success": true, ...}`, and a refused action is
  `{"success": false, "error": {...}}` from `core.exceptions`, and
* the filter and option lists come from Django, never typed out in React, so a new
  workspace or decision cannot silently go missing from a dropdown.

Remits are enforced per view. Reading the account table needs the Operations or Super remit
because it shows contact details; monitoring screens accept any administrator.
"""
from __future__ import annotations

from django.http import HttpResponse
from django.utils import timezone
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import CONTROLLED_ROLES, SELF_SERVICE_ROLES, FarmerProfile, Role, UserRole
from adminpanel import services_accounts, services_ai, services_analytics, services_marketplace
from adminpanel import services_verifications as verifications
from adminpanel.models import VerificationDecision
from adminpanel.permissions import (
    CanDecideVerifications,
    CanManageAccounts,
    CanManageAdministrators,
    CanModerateCatalogue,
    CanReadAdmin,
)
from adminpanel.serializers import (
    AccountRowSerializer,
    BookingRowSerializer,
    DisputeRowSerializer,
    ListingRowSerializer,
    OrderRowSerializer,
    VerificationDecisionSerializer,
)
from adminpanel.tiers import Tier, remit_of, tiers_of
from core.exceptions import api_error_response
from core.pagination import StandardResultsPagination


def _fail(exc):
    return api_error_response(exc.code, exc.message, status_code=exc.status_code)


class RejectsBadFilters:
    """Turn a refused query parameter into the platform's JSON 400 instead of a 500.

    `get_queryset` may raise `AdminActionError` when a filter value is not one the model
    offers. Ignoring that and returning the unfiltered table would look like a working
    screen to the administrator while quietly discarding what they asked for.
    """

    def list(self, request, *args, **kwargs):
        try:
            queryset = self.filter_queryset(self.get_queryset())
        except services_accounts.AdminActionError as exc:
            return _fail(exc)
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        serializer = self.get_serializer(queryset, many=True)
        return Response({"success": True, "count": queryset.count(),
                         "results": serializer.data})


def _int_param(request, name, default=None, *, minimum=0, maximum=10_000):
    raw = (request.query_params.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(minimum, min(int(raw), maximum))
    except (TypeError, ValueError):
        return default


class AdminMeView(APIView):
    """What this administrator may do, so React renders only real actions."""

    permission_classes = [IsAuthenticated, CanReadAdmin]

    def get(self, request):
        from adminpanel.permissions import remit_payload

        user = request.user
        return Response({
            "success": True,
            "username": user.username,
            "is_superuser": user.is_superuser,
            "remit": remit_payload(user),
        })


class AdminOptionsView(APIView):
    """Every choice list the admin screens read, from the server."""

    permission_classes = [IsAuthenticated, CanReadAdmin]

    def get(self, request):
        languages = [{"value": value, "label": label}
                     for value, label in FarmerProfile.Language.choices]
        return Response({
            "success": True,
            "workspaces": [
                {"value": role.value, "label": role.label,
                 "controlled": role.value in [str(r) for r in CONTROLLED_ROLES]}
                for role in Role
            ],
            "self_service_workspaces": [str(r) for r in SELF_SERVICE_ROLES],
            "controlled_workspaces": [str(r) for r in CONTROLLED_ROLES],
            "account_states": [{"value": value, "label": label}
                               for value, label in FarmerProfile.AccountState.choices
                               if value != FarmerProfile.AccountState.DELETION_REQUESTED],
            "listing_statuses": [{"value": value, "label": label}
                                 for value, label in _choices("marketplace.ProduceListing",
                                                              "Status")],
            "order_statuses": [{"value": value, "label": label}
                               for value, label in _choices("orders.Order", "Status")],
            "booking_statuses": [{"value": value, "label": label}
                                 for value, label in _choices("equipment.Booking", "Status")],
            "decisions": [{"value": value, "label": label}
                          for value, label in VerificationDecision.Decision.choices],
            "verification_workspaces": verifications.reviewable_roles(),
            "admin_tiers": [{"value": tier.value, "label": tier.label,
                             "remit": remit_of(tier.value)}
                            for tier in Tier],
            "exports": [{"value": key, "label": label}
                        for key, label in services_analytics.EXPORTS.items()],
            "languages": languages,
            "held_tiers": tiers_of(request.user),
            "documents_note": (
                "AgriSathi stores no qualification or business documents, so the queue "
                "shows the account's own record and the work it has done instead."
            ),
        })


def _choices(model_ref, nested_name):
    from django.apps import apps as django_apps

    model = django_apps.get_model(*model_ref.split("."))
    return getattr(model, nested_name).choices


class AdminUserListView(RejectsBadFilters, ListAPIView):
    """Search every registered account, filtered server-side."""

    serializer_class = AccountRowSerializer
    permission_classes = [IsAuthenticated, CanManageAccounts]
    pagination_class = StandardResultsPagination

    def get_queryset(self):
        p = self.request.query_params
        return services_accounts.user_queryset(
            search=p.get("search", "").strip(),
            role=p.get("role", "").strip(),
            state=p.get("state", "").strip(),
            language=p.get("language", "").strip(),
            verified=p.get("verified", "").strip(),
            days=_int_param(self.request, "days", None, minimum=1, maximum=3650),
        )


class AdminUserDetailView(APIView):
    """One account in full: identity, grants, verifications and record counts."""

    permission_classes = [IsAuthenticated, CanManageAccounts]

    def get(self, request, pk):
        user = _user_or_none(pk)
        if user is None:
            return api_error_response("account_not_found", "No such account.",
                                      status_code=404)
        return Response({"success": True, "account": services_accounts.account_detail(user)})


def _user_or_none(pk):
    from django.contrib.auth.models import User

    return User.objects.select_related("profile").filter(pk=pk).first()


class AdminUserStateView(APIView):
    """Suspend, deactivate or reinstate an account. A reason is mandatory."""

    permission_classes = [IsAuthenticated, CanManageAccounts]

    def post(self, request, pk):
        user = _user_or_none(pk)
        if user is None:
            return api_error_response("account_not_found", "No such account.", status_code=404)
        try:
            result = services_accounts.set_account_state(
                user,
                (request.data.get("state") or "").strip(),
                reason=request.data.get("reason") or "",
                actor=request.user,
                request=request,
            )
        except services_accounts.AdminActionError as exc:
            return _fail(exc)
        return Response({"success": True, **result})


class AdminDeletionRequestListView(APIView):
    """The owner-initiated account-closure queue."""

    permission_classes = [IsAuthenticated, CanManageAccounts]

    def get(self, request):
        status = (request.query_params.get("status") or "").strip() or None
        try:
            rows = services_accounts.list_deletion_requests(status=status)
        except services_accounts.AdminActionError as exc:
            return _fail(exc)
        return Response({"success": True, "count": len(rows), "results": rows})


class AdminDeletionDecisionView(APIView):
    """Approve (anonymise + close) or decline a deletion request. A reason is mandatory."""

    permission_classes = [IsAuthenticated, CanManageAccounts]

    def post(self, request, pk):
        try:
            result = services_accounts.decide_deletion_request(
                pk,
                decision=(request.data.get("decision") or "").strip(),
                reason=request.data.get("reason") or "",
                actor=request.user,
                request=request,
            )
        except services_accounts.AdminActionError as exc:
            return _fail(exc)
        return Response({"success": True, **result})


class AdminUserRoleGrantView(APIView):
    """Hand out a workspace. The Administrator workspace is Super Admin only."""

    permission_classes = [IsAuthenticated, CanManageAccounts]

    def post(self, request, pk):
        user = _user_or_none(pk)
        if user is None:
            return api_error_response("account_not_found", "No such account.", status_code=404)
        try:
            result = services_accounts.grant_workspace(
                user,
                (request.data.get("role") or "").strip(),
                actor=request.user,
                note=request.data.get("note") or "",
                approved=bool(request.data.get("approved", True)),
            )
        except services_accounts.AdminActionError as exc:
            return _fail(exc)
        return Response({"success": True, "grant": result})


class AdminUserRoleRevokeView(APIView):
    permission_classes = [IsAuthenticated, CanManageAccounts]

    def post(self, request, pk):
        user = _user_or_none(pk)
        if user is None:
            return api_error_response("account_not_found", "No such account.", status_code=404)
        try:
            result = services_accounts.revoke_workspace(
                user,
                (request.data.get("role") or "").strip(),
                actor=request.user,
                request=request,
                reason=request.data.get("reason") or "",
            )
        except services_accounts.AdminActionError as exc:
            return _fail(exc)
        return Response({"success": True, "revoked": result})


class AdminTierListView(APIView):
    """The remits, and which accounts hold each one. Super Admin only."""

    permission_classes = [IsAuthenticated, CanManageAdministrators]

    def get(self, request):
        from adminpanel.tiers import admin_groups, ensure_groups

        ensure_groups()
        holders = {}
        for tier, name in admin_groups().items():
            rows = UserRole.objects.filter(role=Role.ADMIN, is_approved=True,
                                           user__groups__name=name).select_related("user")
            holders[tier] = [
                {"id": grant.user_id, "username": grant.user.username,
                 "verified_at": grant.verified_at, "expires_at": grant.expires_at}
                for grant in rows
            ]
        return Response({"success": True, "holders": holders})


class AdminTierAssignView(APIView):
    """Put an administrator into a remit. This is the most privileged write in the panel."""

    permission_classes = [IsAuthenticated, CanManageAdministrators]

    def post(self, request, pk):
        from django.contrib.auth.models import User

        from adminpanel.services_accounts import AdminActionError
        from adminpanel.tiers import set_tier

        user = User.objects.filter(pk=pk).first()
        if user is None:
            return api_error_response("account_not_found", "No such account.", status_code=404)
        tier = (request.data.get("tier") or "").strip()
        if not (request.data.get("reason") or "").strip():
            return api_error_response("reason_required",
                                      "Say why this remit is changing.", status_code=400)
        try:
            held = set_tier(user, tier)
        except ValueError:
            return api_error_response("unknown_tier",
                                      f"'{tier}' is not an administrator remit.", status_code=400)
        except AdminActionError as exc:
            return _fail(exc)

        from audit.models import AuditEvent
        from audit.services import record

        record(
            AuditEvent.Action.ADMIN_TIER_ASSIGNED,
            actor=request.user,
            target=user,
            workspace=Role.ADMIN,
            detail={"tier": tier, "reason": (request.data.get("reason") or "")[:200]},
            request=request,
        )
        return Response({"success": True, "username": user.username, "tiers": held})


class VerificationPendingView(APIView):
    """Grants awaiting a first decision, plus approved grants whose credentials lapsed."""

    permission_classes = [IsAuthenticated, CanDecideVerifications]

    def get(self, request):
        p = request.query_params
        try:
            rows = verifications.pending_queue(
                role=p.get("role", "").strip(),
                search=p.get("search", "").strip(),
                waiting_at_least=_int_param(request, "waiting_at_least", 0, maximum=3650),
            )
        except services_accounts.AdminActionError as exc:
            return _fail(exc)
        return Response({
            "success": True,
            "count": len(rows),
            "counts": verifications.queue_counts(),
            "results": rows,
        })


class VerificationDecideView(APIView):
    permission_classes = [IsAuthenticated, CanDecideVerifications]

    def post(self, request, grant_id):
        try:
            result = verifications.decide(
                grant_id,
                (request.data.get("decision") or "").strip(),
                reason=request.data.get("reason") or "",
                actor=request.user,
                expires_at=request.data.get("expires_at"),
                request=request,
            )
        except services_accounts.AdminActionError as exc:
            return _fail(exc)
        return Response({"success": True, "decision": result})


class VerificationHistoryView(RejectsBadFilters, ListAPIView):
    serializer_class = VerificationDecisionSerializer
    permission_classes = [IsAuthenticated, CanDecideVerifications]
    pagination_class = StandardResultsPagination

    def get_queryset(self):
        p = self.request.query_params
        qs = VerificationDecision.objects.select_related("grant", "decided_by")
        if p.get("decision"):
            qs = qs.filter(decision=p["decision"].strip())
        if p.get("role"):
            qs = qs.filter(role_snapshot=p["role"].strip())
        if p.get("search"):
            qs = qs.filter(username_snapshot__icontains=p["search"].strip())
        return qs.order_by("-created_at", "-id")


class AdminListingListView(RejectsBadFilters, ListAPIView):
    serializer_class = ListingRowSerializer
    permission_classes = [IsAuthenticated, CanModerateCatalogue]
    pagination_class = StandardResultsPagination

    def get_queryset(self):
        p = self.request.query_params
        return services_marketplace.listings(
            search=p.get("search", "").strip(),
            status=p.get("status", "").strip(),
            state=p.get("state", "").strip(),
            seller=p.get("seller", "").strip(),
        )


class AdminListingActionView(APIView):
    permission_classes = [IsAuthenticated, CanModerateCatalogue]

    def post(self, request, pk):
        from marketplace.models import ProduceListing

        listing = ProduceListing.objects.select_related("seller", "farm").filter(pk=pk).first()
        if listing is None:
            return api_error_response("listing_not_found", "No such listing.", status_code=404)
        action = (request.data.get("action") or "").strip()
        try:
            if action == "remove":
                result = services_marketplace.remove_listing(
                    listing, reason=request.data.get("reason") or "",
                    actor=request.user, request=request)
            elif action == "restore":
                result = services_marketplace.restore_listing(
                    listing, reason=request.data.get("reason") or "",
                    actor=request.user, request=request)
            else:
                return api_error_response(
                    "unknown_action", "Choose either 'remove' or 'restore'.", status_code=400)
        except services_accounts.AdminActionError as exc:
            return _fail(exc)
        return Response({"success": True, "listing": result})


class AdminOrderListView(RejectsBadFilters, ListAPIView):
    serializer_class = OrderRowSerializer
    permission_classes = [IsAuthenticated, CanModerateCatalogue]
    pagination_class = StandardResultsPagination

    def get_queryset(self):
        p = self.request.query_params
        return services_marketplace.orders(
            search=p.get("search", "").strip(),
            status=p.get("status", "").strip(),
            buyer=p.get("buyer", "").strip(),
            seller=p.get("seller", "").strip(),
        )


class AdminOrderActionView(APIView):
    permission_classes = [IsAuthenticated, CanModerateCatalogue]

    def post(self, request, pk):
        from orders.models import Order

        order = Order.objects.select_related("listing", "buyer", "seller").filter(pk=pk).first()
        if order is None:
            return api_error_response("order_not_found", "No such order.", status_code=404)
        try:
            result = services_marketplace.cancel_order(
                order, reason=request.data.get("reason") or "",
                actor=request.user, request=request)
        except services_accounts.AdminActionError as exc:
            return _fail(exc)
        return Response({"success": True, "order": result})


class AdminBookingListView(RejectsBadFilters, ListAPIView):
    serializer_class = BookingRowSerializer
    permission_classes = [IsAuthenticated, CanModerateCatalogue]
    pagination_class = StandardResultsPagination

    def get_queryset(self):
        p = self.request.query_params
        return services_marketplace.bookings(
            search=p.get("search", "").strip(),
            status=p.get("status", "").strip(),
            equipment_owner=p.get("owner", "").strip(),
        )


class AdminBookingActionView(APIView):
    permission_classes = [IsAuthenticated, CanModerateCatalogue]

    def post(self, request, pk):
        from equipment.models import Booking

        booking = Booking.objects.select_related("equipment", "renter",
                                                "equipment__owner").filter(pk=pk).first()
        if booking is None:
            return api_error_response("booking_not_found", "No such booking.", status_code=404)
        try:
            result = services_marketplace.cancel_booking(
                booking, reason=request.data.get("reason") or "",
                actor=request.user, request=request)
        except services_accounts.AdminActionError as exc:
            return _fail(exc)
        return Response({"success": True, "booking": result})


class AdminDisputeListView(RejectsBadFilters, ListAPIView):
    """Open trade complaints, read from the support queue that already holds them."""

    serializer_class = DisputeRowSerializer
    permission_classes = [IsAuthenticated, CanModerateCatalogue]
    pagination_class = StandardResultsPagination

    def get_queryset(self):
        return services_marketplace.disputes()


class AdminMarketplaceSummaryView(APIView):
    permission_classes = [IsAuthenticated, CanModerateCatalogue]

    def get(self, request):
        return Response({"success": True, **services_marketplace.marketplace_counts()})


class AdminAnalyticsView(APIView):
    permission_classes = [IsAuthenticated, CanReadAdmin]

    def get(self, request):
        months = _int_param(request, "months", 12, minimum=1, maximum=36)
        return Response({"success": True, **services_analytics.overview(months=months)})


class AdminAnalyticsExportView(APIView):
    """CSV or PDF of an authorised admin table, generated the same way farmer reports are."""

    permission_classes = [IsAuthenticated, CanReadAdmin]

    def get(self, request):
        kind = (request.query_params.get("report") or "").strip()
        # "format" is reserved by DRF content negotiation, so the parameter is file_format.
        export_format = (request.query_params.get("file_format") or "csv").strip().lower()
        if kind not in services_analytics.EXPORTS:
            return api_error_response(
                "unknown_report",
                "Choose one of the authorised admin reports.",
                errors={"allowed": list(services_analytics.EXPORTS)},
                status_code=404,
            )
        if export_format not in ("csv", "pdf"):
            return api_error_response("unknown_format", "Export format must be csv or pdf.",
                                      status_code=400)
        months = _int_param(request, "months", 12, minimum=1, maximum=36)
        from reports.renderers import render_csv, render_pdf

        report = services_analytics.report_data(kind, months=months)
        generated_at = timezone.localtime()
        period = f"last {months} months" if kind == "monthly_trend" else "as at today"
        if export_format == "csv":
            body = render_csv(report, generated_at, request.user.username, period,
                              owner_label="Requested by").encode("utf-8-sig")
            content_type, extension = "text/csv", "csv"
        else:
            body = render_pdf(report, generated_at, request.user.username, period,
                              owner_label="Requested by")
            content_type, extension = "application/pdf", "pdf"

        from audit.models import AuditEvent
        from audit.services import record

        record(
            AuditEvent.Action.REPORT_EXPORTED,
            actor=request.user,
            detail={"report": kind, "format": export_format, "rows": len(report.rows)},
            request=request,
        )
        filename = f"agrisathi-admin-{kind}.{extension}"
        response = HttpResponse(body, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class AdminAiHealthView(APIView):
    """Model, integration and failure counts. Never a key, never a conversation."""

    permission_classes = [IsAuthenticated, CanReadAdmin]

    def get(self, request):
        days = _int_param(request, "days", 30, minimum=1, maximum=365)
        return Response({"success": True, **services_ai.health(days=days)})


class AdminAiAlertsView(APIView):
    permission_classes = [IsAuthenticated, CanReadAdmin]

    def get(self, request):
        days = _int_param(request, "days", 30, minimum=1, maximum=365)
        return Response({"success": True,
                         "alerts": services_ai.alerts(days=days)})
