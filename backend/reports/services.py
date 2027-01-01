"""Report data assembly (Feature 22).

Pure builder functions that return a `ReportData` dict describing a table
(columns + stringified rows) plus a summary block of label/value totals.
Views pass these to `reports.renderers` to produce CSV or PDF bytes.

Everything is farmer-scoped and computed live from the requester's own rows.
Money comes ONLY from farm_finance.Transaction (the single ledger) - we do not
scan orders. See analytics/services.py for the accounting rules.
"""
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone

from analytics import services
from farms.models import Farm
from crops.models import Crop
from farm_finance.models import Transaction


@dataclass
class ReportData:
    name: str
    columns: list
    rows: list = field(default_factory=list)          # list[list[str]]
    summary: list = field(default_factory=list)       # list[tuple[label, value]]


def fmt(value):
    """Render a cell value as a display string (Decimals to 2 dp)."""
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    if value is None:
        return ""
    if isinstance(value, (datetime,)):
        return value.isoformat()
    return str(value)


def period_label(date_from, date_to):
    today = timezone.localdate()
    start = date_from.isoformat() if date_from else "beginning"
    end = date_to.isoformat() if date_to else today.isoformat()
    return f"{start} to {end}"


def farm_summary(farmer, date_from=None, date_to=None):
    """Farms, area, total crop counts and active crop counts per farm.

    When a period is given, a crop is counted if its planted_date falls in the
    window (crops with no planted_date are always included)."""
    data = ReportData(
        name="Farm Summary",
        columns=["Farm", "Village", "District", "Area", "Unit",
                 "Soil", "Crops", "Active Crops"],
    )
    qs = Farm.objects.filter(owner=farmer)
    total_area = Decimal("0")
    total_crops = 0
    total_active = 0

    for farm in qs:
        scoped = Crop.objects.filter(farm=farm)
        if date_from:
            scoped = scoped.filter(Q(planted_date__gte=date_from) | Q(planted_date__isnull=True))
        if date_to:
            scoped = scoped.filter(Q(planted_date__lte=date_to) | Q(planted_date__isnull=True))
        crop_count = scoped.count()
        active_count = scoped.filter(status=Crop.Status.ACTIVE).count()
        area = farm.area or Decimal("0")
        total_area += area
        total_crops += crop_count
        total_active += active_count
        data.rows.append([
            farm.name, farm.village, farm.district, fmt(area), farm.area_unit,
            farm.get_soil_type_display(), str(crop_count), str(active_count),
        ])
    data.summary = [
        ("Farms", str(qs.count())),
        ("Total area", fmt(services.money(total_area))),
        ("Total crops", str(total_crops)),
        ("Active crops", str(total_active)),
    ]
    return data


def financial_ledger(farmer, date_from=None, date_to=None, farm=None):
    """Full transaction ledger for the period plus income/expense/net totals."""
    data = ReportData(
        name="Financial Ledger",
        columns=["Date", "Type", "Category", "Farm", "Crop", "Description", "Amount"],
    )
    qs = services.ledger_queryset(Transaction, farmer, date_from, date_to, farm)
    qs = qs.select_related("farm", "crop").order_by("date", "created_at")
    for tx in qs:
        amount = tx.amount if tx.type == Transaction.Type.INCOME else -tx.amount
        data.rows.append([
            tx.date.isoformat(), tx.get_type_display(), tx.category,
            tx.farm.name if tx.farm_id else "Unassigned",
            _crop_label(tx.crop), tx.description, fmt(amount),
        ])
    t = services.totals(qs)
    data.summary = [
        ("Transactions", str(qs.count())),
        ("Income total", fmt(t["income"])),
        ("Expense total", fmt(t["expense"])),
        ("Net (income - expense)", fmt(t["net"])),
    ]
    return data


def crop_performance(farmer, date_from=None, date_to=None):
    """Per crop: planted area, expense total, income total, net and a margin
    note. Crops come from the farmer's own farms; money from the ledger joined
    on Transaction.crop."""
    data = ReportData(
        name="Crop Performance",
        columns=["Crop", "Farm", "Season", "Area", "Unit",
                 "Income", "Expense", "Net", "Margin"],
    )
    crops = (Crop.objects.filter(farm__owner=farmer)
             .select_related("farm").order_by("farm__name", "crop_name"))
    for crop in crops:
        txs = Transaction.objects.filter(crop=crop, farmer=farmer)
        if date_from:
            txs = txs.filter(date__gte=date_from)
        if date_to:
            txs = txs.filter(date__lte=date_to)
        t = services.totals(txs)
        income, expense, net = t["income"], t["expense"], t["net"]
        if expense > 0:
            margin = (net / expense * Decimal("100")).quantize(Decimal("0.01"))
            note = f"{margin}% return on expense"
        elif income > 0:
            note = "income only (no recorded expense)"
        else:
            note = "no recorded transactions"
        data.rows.append([
            _crop_label(crop), crop.farm.name if crop.farm_id else "Unassigned",
            crop.get_season_display(), fmt(crop.area or Decimal("0")),
            crop.area_unit or (crop.farm.area_unit if crop.farm else ""),
            fmt(income), fmt(expense), fmt(net), note,
        ])
    # grand totals over all crops for the period
    all_tx = services.ledger_queryset(Transaction, farmer, date_from, date_to)
    all_tx = all_tx.filter(crop__isnull=False)
    t = services.totals(all_tx)
    data.summary = [
        ("Crops", str(crops.count())),
        ("Crop income total", fmt(t["income"])),
        ("Crop expense total", fmt(t["expense"])),
        ("Crop net", fmt(t["net"])),
    ]
    return data


def _crop_label(crop):
    if crop is None:
        return "Unassigned"
    label = crop.crop_name
    if crop.variety:
        label = f"{label} ({crop.variety})"
    return label
