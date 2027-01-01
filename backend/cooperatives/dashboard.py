"""FPO / cooperative manager dashboard.

Every value is a live `Count` or `Sum` over this installation's own rows, scoped to the
societies the caller manages - a manager who has just been granted the workspace reads
real zeros rather than a friendly invented number, and a sum over no rows is reported as
0.

Deliberately not published: a money total for the bulk sale offers. `BulkSaleListing`
stores quantity in tonnes and price per quintal, and turning one into the other is a unit
assumption the society never made, so `sale_value` / `est_sale_value` would be an invented
number. The honest version of that metric is `reserved_tonnes` - tonnes the manager has
already marked as taken - and that is what is here instead. Per-offer prices remain in the
list API, where the buyer does their own maths.

`today` arrives through the registry contract (`build(user, today)`). Nothing here windows
by calendar day: join requests, asks and offers are all status aggregates, so the parameter
is accepted and unused rather than quietly repurposed.
"""
from __future__ import annotations

from decimal import Decimal

from django.db.models import Sum

from accounts.models import Role
from dashboards.registry import metric, register

ZERO = Decimal("0.00")


def _round2(total):
    """Same two-decimal float convention as `dashboards.services._money`.

    Used for tonnes and for an ask's quantity, whose unit the society names itself
    (bag, kg, litre, set) - the helper only rounds, it never assumes a unit.
    """
    return float(round(total if total is not None else ZERO, 2))


@register(Role.COOPERATIVE)
def build(user, today):
    from cooperatives import services
    from cooperatives.models import (BulkPurchaseRequest, BulkSaleListing, Cooperative,
                                     CooperativeMember)
    from notifications.models import Notification

    societies = Cooperative.objects.filter(manager=user)
    memberships = CooperativeMember.objects.filter(cooperative__manager=user)
    approved = memberships.filter(status=CooperativeMember.Status.APPROVED)
    requests = memberships.filter(status__in=services.DECIDABLE)
    purchases = BulkPurchaseRequest.objects.filter(cooperative__manager=user)
    open_asks = purchases.filter(status__in=services.SEEKING)
    sales = BulkSaleListing.objects.filter(cooperative__manager=user)
    listed = sales.filter(status__in=services.LISTED)

    return {
        "metrics": [
            metric("societies", "Societies I manage", societies.count()),
            metric("members", "Approved members", approved.count()),
            metric("join_requests", "Join requests to review", requests.count(),
                   "approve them from the cooperative page"),
            metric("open_purchases", "Open bulk purchase asks", open_asks.count()),
            metric("tonnes_sought", "Tonnes sought in open asks",
                   _round2(open_asks.aggregate(s=Sum("quantity"))["s"])),
            metric("live_sales", "Bulk sales on offer", listed.count()),
            metric("tonnes_for_sale", "Tonnes for sale",
                   _round2(listed.aggregate(s=Sum("quantity_tonnes"))["s"])),
            metric("reserved_tonnes", "Tonnes already reserved",
                   _round2(sales.filter(
                       status=BulkSaleListing.Status.RESERVED
                   ).aggregate(s=Sum("quantity_tonnes"))["s"])),
            metric("unread_notifications", "Unread notifications",
                   Notification.objects.filter(user=user, is_read=False).count()),
        ],
        "focus": {
            "join_requests": [
                {
                    "id": row.id,
                    "farmer": row.farmer.username,
                    "cooperative": row.cooperative.name,
                    "note": row.note,
                    "created_at": row.created_at,
                }
                for row in requests.select_related("farmer", "cooperative")
                                   .order_by("created_at", "id")[:5]
            ],
            "open_purchases": [
                {
                    "id": row.id,
                    "title": row.title,
                    "input_type": row.input_type,
                    "quantity": _round2(row.quantity),
                    "unit": row.unit,
                    "cooperative": row.cooperative.name,
                    "needed_by": row.needed_by,
                }
                for row in open_asks.select_related("cooperative")
                                    .order_by("needed_by", "created_at", "id")[:5]
            ],
        },
    }
