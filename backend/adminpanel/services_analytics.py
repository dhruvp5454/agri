"""Platform analytics for administrators, computed live from the apps that own each record.

Nothing here is stored, sampled or estimated. An installation with no farmers legitimately
returns zeros, and the charts draw those zeros. Each section names its source table so the
screen can say where a number came from instead of presenting it as a platform truth.
"""
from __future__ import annotations

from django.contrib.auth.models import User
from django.db.models import Count, Q, Sum, Value
from django.db.models.functions import Coalesce, NullIf, TruncMonth
from django.utils import timezone

from accounts.models import FarmerProfile, Role, UserRole
from crops.models import Crop
from farms.models import Farm
from reports.services import ReportData

#: Feature usage, reported as row counts in the table that owns the feature.
SERVICE_USAGE = (
    ("AI assistant replies", "assistant.Message", Q(role="assistant")),
    ("Crop recommendations", "recommendations.CropRecommendation", Q()),
    ("Disease photo analyses", "disease_detection.Prediction", Q(status="ok")),
    ("Disease analyses that failed", "disease_detection.Prediction",
     ~Q(status="ok")),
    ("Soil tests", "soil.SoilTest", Q()),
    ("Weather alerts issued", "weather.WeatherAlert", Q()),
    ("Mandi price records", "market_prices.MarketPrice", Q()),
    ("Produce listings", "marketplace.ProduceListing", Q()),
    ("Orders", "orders.Order", Q()),
    ("Equipment bookings", "equipment.Booking", Q()),
    ("Consultation requests", "consultations.ConsultationRequest", Q()),
    ("Field visits", "field_operations.FieldVisit", Q()),
    ("Support tickets", "support.Ticket", Q()),
    ("Traceable lots published", "traceability.ProduceBatch", Q(status="published")),
    ("Public trace scans", "traceability.BatchScan", Q()),
    ("Insurance claims", "insurance.InsuranceClaim", Q()),
    ("Season plans", "planning.SeasonPlan", Q()),
    ("Community posts", "community.Post", Q()),
    ("Offline sync batches", "offline.SyncBatch", Q()),
    ("Copilot briefs", "copilot.CopilotBrief", Q()),
)


def _model(ref):
    from django.apps import apps as django_apps

    return django_apps.get_model(*ref.split("."))


def accounts_section():
    """Who is on the platform: total, per workspace, per region, per language."""
    grants = list(UserRole.objects.values("role", "is_approved").annotate(n=Count("id")))
    per_role: dict[str, dict] = {}
    for row in grants:
        bucket = per_role.setdefault(
            row["role"], {"role": row["role"],
                          "label": Role(row["role"]).label if row["role"] in Role.values
                          else row["role"],
                          "grants": 0, "approved": 0, "pending": 0}
        )
        bucket["grants"] += row["n"]
        if row["is_approved"]:
            bucket["approved"] += row["n"]
        else:
            bucket["pending"] += row["n"]
    regions = list(
        FarmerProfile.objects.exclude(state="")
        .values("state")
        .annotate(accounts=Count("user"))
        .order_by("-accounts")[:20]
    )
    languages = list(
        FarmerProfile.objects.values("preferred_language")
        .annotate(accounts=Count("user"))
        .order_by("-accounts")
    )
    return {
        "total_users": User.objects.count(),
        "active_users": User.objects.filter(is_active=True).count(),
        "suspended_users": User.objects.filter(
            profile__account_state=FarmerProfile.AccountState.SUSPENDED).count(),
        "deactivated_users": User.objects.filter(
            profile__account_state=FarmerProfile.AccountState.DEACTIVATED).count(),
        "accounts_with_profile": FarmerProfile.objects.exclude(state="").count(),
        "by_role": sorted(per_role.values(), key=lambda r: -r["grants"]),
        "by_region": regions,
        "by_language": languages,
        "profiles_incomplete": FarmerProfile.objects.filter(
            Q(full_name="") | Q(phone="") | Q(location="") | Q(state="")
            | Q(farming_experience_years=0)
        ).count(),
    }


def land_section():
    """Farms and cultivated area, kept per unit because acres and hectares do not add up."""
    farms = Farm.objects.all()
    by_unit = list(farms.values("area_unit").annotate(
        farms=Count("id"), total_area=Sum("area")).order_by("-total_area"))
    active = Crop.objects.filter(status=Crop.Status.ACTIVE)
    # A crop left blank inherits its farm's unit, so resolve it before summing. The blank
    # has to be a Value(): as a bare string Django reads it as another field name.
    blank = Value("")
    effective_unit = Coalesce(NullIf("area_unit", blank), "farm__area_unit")
    crop_area = list(
        active.values(unit=effective_unit).annotate(
            crops=Count("id"), total_area=Sum("area")).order_by("-total_area")
    )
    by_crop = list(
        active.values("crop_name").annotate(crops=Count("id")).order_by("-crops")[:20]
    )
    return {
        "farms": farms.count(),
        "farms_by_unit": [
            {"unit": row["area_unit"], "unit_label": Farm.AreaUnit(row["area_unit"]).label
             if row["area_unit"] in Farm.AreaUnit.values else row["area_unit"],
             "farms": row["farms"],
             "total_area": float(round(row["total_area"] or 0, 3))}
            for row in by_unit
        ],
        "crops_active": active.count(),
        "crops_total": Crop.objects.count(),
        "crop_area_by_unit": [
            {"unit": row["unit"] or "unit not recorded", "crops": row["crops"],
             "total_area": float(round(row["total_area"] or 0, 3))}
            for row in crop_area
        ],
        "top_crops": [{"crop": row["crop_name"], "crops": row["crops"]} for row in by_crop],
    }


def trade_section():
    from equipment.models import Booking
    from logistics.models import TransportRequest, Vehicle
    from marketplace.models import ProduceListing
    from orders.models import Order
    from warehouse.models import StorageBooking

    completed = Order.objects.filter(status=Order.Status.COMPLETED)
    return {
        "listings_total": ProduceListing.objects.count(),
        "listings_live": ProduceListing.objects.exclude(
            status=ProduceListing.Status.REMOVED).count(),
        "listings_by_state": list(
            ProduceListing.objects.values("state").annotate(n=Count("id")).order_by("-n")[:20]
        ),
        "orders_total": Order.objects.count(),
        "orders_by_status": [
            {"status": row["status"],
             "label": Order.Status(row["status"]).label,
             "count": row["n"]}
            for row in Order.objects.values("status").annotate(n=Count("id"))
        ],
        "orders_completed_value": float(round(completed.aggregate(s=Sum("total"))["s"] or 0, 2)),
        "bookings_total": Booking.objects.count(),
        "bookings_by_status": [
            {"status": row["status"], "label": Booking.Status(row["status"]).label,
             "count": row["n"]}
            for row in Booking.objects.values("status").annotate(n=Count("id"))
        ],
        "bookings_completed_value": float(round(
            Booking.objects.filter(status=Booking.Status.COMPLETED)
            .aggregate(s=Sum("quoted_total"))["s"] or 0, 2)),
        "vehicles": Vehicle.objects.count(),
        "transport_requests": TransportRequest.objects.count(),
        "storage_bookings": StorageBooking.objects.count(),
    }


def usage_section():
    """Row counts per feature table - what people actually used."""
    rows = []
    for label, ref, predicate in SERVICE_USAGE:
        try:
            model = _model(ref)
        except LookupError:  # pragma: no cover - apps ship together
            continue
        rows.append({"label": label, "table": ref,
                     "count": model.objects.filter(predicate).count()})
    rows.sort(key=lambda row: -row["count"])
    return rows


def trend_section(months: int = 12):
    """Monthly registrations and trade, newest month last for a left-to-right chart."""
    months = max(1, min(int(months or 12), 36))
    since = timezone.localtime() - timezone.timedelta(days=months * 31)

    def by_month(qs, field="created_at"):
        rows = (
            qs.filter(**{f"{field}__gte": since})
            .annotate(month=TruncMonth(field))
            .values("month")
            .annotate(n=Count("id"))
        )
        return {row["month"]: row["n"] for row in rows if row["month"]}

    from crops.models import Crop
    from equipment.models import Booking
    from marketplace.models import ProduceListing
    from orders.models import Order

    series = {
        "new_accounts": by_month(User.objects.all(), "date_joined"),
        "new_farms": by_month(Farm.objects.all()),
        "new_crops": by_month(Crop.objects.all()),
        "new_listings": by_month(ProduceListing.objects.all()),
        "new_orders": by_month(Order.objects.all()),
        "new_bookings": by_month(Booking.objects.all()),
    }
    months_seen = sorted(set().union(*[set(keys) for keys in series.values()]))
    out = []
    for month in months_seen:
        row = {"month": month.strftime("%Y-%m"), "label": month.strftime("%b %Y")}
        for name, mapping in series.items():
            row[name] = mapping.get(month, 0)
        out.append(row)
    return {"months": months, "rows": out}


def verification_section():
    from adminpanel.services_verifications import queue_counts

    return queue_counts()


def support_section():
    from consultations.models import ConsultationRequest
    from support.models import Ticket

    open_tickets = Ticket.objects.exclude(
        status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED])
    return {
        "tickets_total": Ticket.objects.count(),
        "tickets_open": open_tickets.count(),
        "tickets_unassigned": open_tickets.filter(assignee__isnull=True).count(),
        "tickets_by_priority": [
            {"priority": row["priority"], "label": Ticket.Priority(row["priority"]).label,
             "count": row["n"]}
            for row in Ticket.objects.values("priority").annotate(n=Count("id"))
        ],
        "tickets_by_category": [
            {"category": row["category"], "label": Ticket.Category(row["category"]).label,
             "count": row["n"]}
            for row in Ticket.objects.values("category").annotate(n=Count("id"))
        ],
        "consultations_open": ConsultationRequest.objects.filter(
            status__in=ConsultationRequest.OPEN_STATUSES).count(),
    }


def overview(*, months: int = 12) -> dict:
    """Everything the analytics page draws, in one call."""
    from adminpanel.services_ai import health

    return {
        "generated_at": timezone.localtime(),
        "source": "this installation's SQLite database",
        "accounts": accounts_section(),
        "land": land_section(),
        "trade": trade_section(),
        "usage": usage_section(),
        "trends": trend_section(months=months),
        "verification": verification_section(),
        "support": support_section(),
        "ai": health(),
    }


#: The exports offered on the analytics page. Each one is a table, not a chart.
EXPORTS = {
    "registrations_by_role": "Registrations by workspace",
    "registrations_by_region": "Registrations by region",
    "monthly_trend": "Monthly activity trend",
    "service_usage": "Most-used services",
    "marketplace_activity": "Marketplace and trade activity",
}


def report_data(kind: str, *, months: int = 12) -> ReportData:
    """Build one exportable table from the same functions the screen reads."""
    if kind not in EXPORTS:
        raise ValueError(f"'{kind}' is not an authorised admin report.")
    name = EXPORTS[kind]

    if kind == "registrations_by_role":
        data = ReportData(name=name,
                          columns=["Workspace", "Grants", "Approved", "Pending"])
        for row in accounts_section()["by_role"]:
            data.rows.append([row["label"], row["grants"], row["approved"], row["pending"]])
        data.summary = [("Accounts on platform", User.objects.count())]
        return data

    if kind == "registrations_by_region":
        data = ReportData(name=name, columns=["Region", "Accounts"])
        for row in accounts_section()["by_region"]:
            data.rows.append([row["state"], row["accounts"]])
        if not data.rows:
            data.rows = [["No account has a region recorded", ""]]
        return data

    if kind == "monthly_trend":
        data = ReportData(name=name, columns=[
            "Month", "New accounts", "New farms", "New crop records",
            "New listings", "New orders", "New bookings"])
        rows = trend_section(months=months)["rows"]
        for row in rows:
            data.rows.append([row["label"], row["new_accounts"], row["new_farms"],
                              row["new_crops"], row["new_listings"], row["new_orders"],
                              row["new_bookings"]])
        data.summary = [("Months covered", len(rows))]
        return data

    if kind == "service_usage":
        data = ReportData(name=name, columns=["Feature", "Rows", "Source table"])
        for row in usage_section():
            data.rows.append([row["label"], row["count"], row["table"]])
        return data

    trade = trade_section()
    data = ReportData(name=name, columns=["Measure", "Value"])
    for label, key in (
        ("Produce listings", "listings_total"),
        ("Listings visible to buyers", "listings_live"),
        ("Orders", "orders_total"),
        ("Value of completed orders", "orders_completed_value"),
        ("Equipment bookings", "bookings_total"),
        ("Value of completed rentals", "bookings_completed_value"),
        ("Transport vehicles", "vehicles"),
        ("Transport requests", "transport_requests"),
        ("Storage bookings", "storage_bookings"),
    ):
        data.rows.append([label, trade[key]])
    for row in trade["orders_by_status"]:
        data.rows.append([f"Orders - {row['label']}", row["count"]])
    return data
