"""Analytics (Feature 18) - pure Decimal money functions over the ledger.

ACCOUNTING RULES (authoritative for this module):
  1. Single source of truth: analytics reads ONLY `farm_finance.Transaction`
     rows. It never scans `orders.Order` or any other app's tables, so there
     is no double counting. Proceeds of a completed Order appear in analytics
     only after the farmer records them as a `crop_sale` income Transaction.
  2. Every Transaction.amount is stored strictly positive; the sign comes
     from `type` ('income' adds, 'expense' subtracts).
  3. net = income_total - expense_total. A negative net is an honest loss.
  4. All monetary outputs are Decimal quantized to 2 decimal places
     (ROUND_HALF_UP). Empty datasets return zeros - never raise, never crash.
  5. Period filters (date_from / date_to) are INCLUSIVE on both ends.
  6. Buckets with no rows (missing months, unassigned farm/crop) are still
     reported - as zero rows under the label "Unassigned".
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.db.models import Count, Q, Sum
from django.utils import timezone

ZERO = Decimal("0.00")


def money(value):
    """Normalize any aggregate result to a 2-dp Decimal (None/'' -> 0.00)."""
    if value is None:
        return ZERO
    if not isinstance(value, Decimal):
        try:
            value = Decimal(str(value))
        except InvalidOperation:
            return ZERO
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def parse_date(value):
    """Parse an ISO yyyy-mm-dd string into a datetime.date, else None."""
    if not value:
        return None
    from datetime import date
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def ledger_queryset(Transaction, farmer, date_from=None, date_to=None, farm=None):
    """Base farmer-scoped Transaction queryset with inclusive period filter."""
    qs = Transaction.objects.filter(farmer=farmer)
    if date_from:
        qs = qs.filter(date__gte=date_from)
    if date_to:
        qs = qs.filter(date__lte=date_to)
    if farm:
        qs = qs.filter(farm_id=farm)
    return qs


def totals(qs):
    """Income, expense and net totals over a Transaction queryset."""
    agg = qs.aggregate(
        income=Sum("amount", filter=Q(type="income")),
        expense=Sum("amount", filter=Q(type="expense")),
    )
    income = money(agg["income"])
    expense = money(agg["expense"])
    return {"income": income, "expense": expense, "net": money(income - expense)}


def summary(qs):
    """Totals + per-category breakdown + transaction count for a period."""
    t = totals(qs)
    rows = (
        qs.values("category", "type")
        .annotate(total=Sum("amount"), count=Count("id"))
        .order_by("type", "category")
    )
    by_category = [
        {"category": r["category"], "type": r["type"], "total": money(r["total"])}
        for r in rows
    ]
    return {
        "income_total": t["income"],
        "expense_total": t["expense"],
        "net_profit": t["net"],
        "by_category": by_category,
        "transaction_count": qs.count(),
    }


def _month_key(dt_date):
    return f"{dt_date.year:04d}-{dt_date.month:02d}"


def monthly_series(qs, months=12):
    """Last `months` calendar months (ending this month), missing months
    filled with zero rows. Aggregation happens in Python so the Decimal
    rounding rules stay identical everywhere."""
    months = max(1, min(int(months or 12), 60))
    today = timezone.localdate()
    keys = []
    y, m = today.year, today.month
    for _ in range(months):
        keys.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    keys.reverse()
    window_start = timezone.datetime(int(keys[0][:4]), int(keys[0][5:7]), 1).date()
    buckets = {k: {"income": Decimal("0"), "expense": Decimal("0")} for k in keys}
    for dt_date, type_value, amount in qs.filter(date__gte=window_start).values_list(
            "date", "type", "amount"):
        key = _month_key(dt_date)
        if key in buckets:
            buckets[key][type_value] += amount
    out = []
    for k in keys:
        income = money(buckets[k]["income"])
        expense = money(buckets[k]["expense"])
        out.append({
            "month": k,
            "income": income,
            "expense": expense,
            "net": money(income - expense),
        })
    return {"months": months, "series": out}


def yearly_totals(qs):
    """All-time totals grouped by calendar year of the transaction date."""
    out = []
    buckets = {}
    for dt_date, type_value, amount in qs.values_list("date", "type", "amount"):
        row = buckets.setdefault(dt_date.year, {"income": Decimal("0"), "expense": Decimal("0")})
        row[type_value] += amount
    for year in sorted(buckets):
        income = money(buckets[year]["income"])
        expense = money(buckets[year]["expense"])
        out.append({
            "year": year,
            "income": income,
            "expense": expense,
            "net": money(income - expense),
        })
    return {"series": out}


def _bucket_breakdown(rows, key, label):
    out = []
    for r in rows:
        income = money(r["income"])
        expense = money(r["expense"])
        out.append({
            key: r[key],
            "label": label(r),
            "income": income,
            "expense": expense,
            "net": money(income - expense),
            "transaction_count": r["count"],
        })
    return out


def by_farm(qs):
    """Per-farm breakdown. Transactions with no farm are grouped under
    'Unassigned'. Farms that never appear in the ledger are omitted (the
    farm-summary report covers zero-activity farms)."""
    rows = (
        qs.values("farm_id", "farm__name")
        .annotate(income=Sum("amount", filter=Q(type="income")),
                  expense=Sum("amount", filter=Q(type="expense")),
                  count=Count("id"))
        .order_by("farm__name")
    )
    return _bucket_breakdown(
        [{**row, "farm": row["farm_id"]} for row in rows],
        "farm",
        lambda r: r["farm__name"] or "Unassigned",
    )


def by_crop(qs):
    """Per-crop breakdown with a stable label 'name (variety) @ farm'.
    Transactions with no crop are grouped under 'Unassigned'."""
    rows = (
        qs.values("crop_id", "crop__crop_name", "crop__variety", "crop__farm__name")
        .annotate(income=Sum("amount", filter=Q(type="income")),
                  expense=Sum("amount", filter=Q(type="expense")),
                  count=Count("id"))
        .order_by("crop__crop_name")
    )

    def label(r):
        if r["crop_id"] is None:
            return "Unassigned"
        name = r["crop__crop_name"]
        if r["crop__variety"]:
            name = f"{name} ({r['crop__variety']})"
        if r["crop__farm__name"]:
            name = f"{name} @ {r['crop__farm__name']}"
        return name

    return _bucket_breakdown(
        [{**row, "crop": row["crop_id"]} for row in rows],
        "crop",
        label,
    )
