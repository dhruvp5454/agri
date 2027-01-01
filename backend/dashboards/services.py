"""Per-workspace dashboard aggregates.

Every value is a live SQL count or sum over this installation's own database. Nothing is
estimated, sampled or pre-written: an empty account legitimately produces zeros, and the
frontend shows them as zeros rather than inventing a nicer number.

The five workspaces whose data spans many apps are built here. Workspaces owned by a
single app register their builder from that app - see `dashboards/registry.py`.
"""
from __future__ import annotations

from django.contrib.auth.models import User
from django.db.models import Count, Q, Sum
from django.utils import timezone

from accounts.models import Role
from accounts.services import approved_roles, workspace_for
from dashboards.registry import BUILDERS, metric, register


def _money(rows, field="amount"):
    total = rows or 0
    return float(round(total, 2))


def _top_confidence(top):
    """Confidence of the first entry the model returned, or None if it stored none."""
    if isinstance(top, list) and top:
        value = top[0].get("confidence")
        if value is not None:
            return round(float(value), 4)
    return None


def _month_start(today=None):
    return (today or timezone.localdate()).replace(day=1)


@register(Role.FARMER)
def _farmer(user, today):
    from calendar_tasks.models import FarmTask
    from copilot.models import CopilotBrief
    from crops.models import Crop
    from farms.models import Farm
    from farm_finance.models import Transaction
    from insurance.models import InsuranceClaim, InsurancePolicy
    from marketplace.models import ProduceListing
    from notifications.models import Notification
    from offline.models import SyncMutation
    from orders.models import Order
    from planning.models import RiskFlag, SeasonPlan
    from recommendations.models import CropRecommendation
    from soil.models import SoilTest
    from traceability.models import ProduceBatch
    from weather.models import WeatherAlert

    month = _month_start(today)
    farms = Farm.objects.filter(owner=user)
    crops = Crop.objects.filter(farm__owner=user)
    tasks = FarmTask.objects.filter(farmer=user)
    tx_month = Transaction.objects.filter(farmer=user, date__gte=month, date__lte=today)
    income = tx_month.filter(type=Transaction.Type.INCOME).aggregate(s=Sum("amount"))["s"]
    expense = tx_month.filter(type=Transaction.Type.EXPENSE).aggregate(s=Sum("amount"))["s"]
    latest = CropRecommendation.objects.filter(farmer=user).order_by("-created_at").first()
    next_task = (
        tasks.exclude(status=FarmTask.Status.COMPLETED)
        .order_by("due_date").first()
    )
    settled = [InsuranceClaim.Status.SETTLED, InsuranceClaim.Status.DECLINED,
               InsuranceClaim.Status.WITHDRAWN, InsuranceClaim.Status.CLOSED]
    my_flags = Q(plan__farmer=user) | Q(plan__isnull=True, farm__owner=user)

    return {
        "metrics": [
            metric("farms", "My farms", farms.count(), "registered in this account"),
            metric("active_crops", "Crops in the ground",
                   crops.filter(status=Crop.Status.ACTIVE).count()),
            metric("pending_tasks", "Open tasks",
                   tasks.exclude(status=FarmTask.Status.COMPLETED).count()),
            metric("overdue_tasks", "Overdue",
                   tasks.exclude(status=FarmTask.Status.COMPLETED)
                       .filter(due_date__lt=today).count(),
                   "past their due date"),
            metric("unread_alerts", "Unread weather alerts",
                   WeatherAlert.objects.filter(farmer=user, is_read=False).count()),
            metric("soil_tests", "Soil tests", SoilTest.objects.filter(farmer=user).count()),
            metric("live_listings", "Produce for sale",
                   ProduceListing.objects.filter(
                       seller=user).exclude(status=ProduceListing.Status.REMOVED).count()),
            metric("purchase_requests", "Requests on my crops",
                   Order.objects.filter(seller=user, status=Order.Status.PENDING).count(),
                   "waiting for you to accept or reject"),
            metric("season_income", "Income this month", _money(income)),
            metric("season_expense", "Expenses this month", _money(expense)),
            metric("month_net", "Net this month", _money((income or 0) - (expense or 0))),
            metric("unread_notifications", "Unread notifications",
                   Notification.objects.filter(user=user, is_read=False).count()),
            metric("open_claims", "Insurance claims in hand",
                   InsuranceClaim.objects.filter(farmer=user).exclude(status__in=settled).count(),
                   "draft, submitted or under review"),
            metric("policy_cover", "Live insurance cover",
                   InsurancePolicy.objects.filter(
                       farmer=user, status__in=[InsurancePolicy.Status.ACTIVE,
                                                InsurancePolicy.Status.RENEWAL_DUE]).count()),
            metric("season_plans", "Seasons planned",
                   SeasonPlan.objects.filter(farmer=user).exclude(
                       status=SeasonPlan.Status.CLOSED).count()),
            metric("open_risk_flags", "Open risk flags",
                   RiskFlag.objects.filter(my_flags, status=RiskFlag.Status.OPEN).count(),
                   "raised from your own records"),
            metric("traceable_lots", "Lots with a QR trace",
                   ProduceBatch.objects.filter(
                       farmer=user, status=ProduceBatch.Status.PUBLISHED).count(),
                   "published - a buyer can scan them"),
            metric("copilot_briefs", "Saved copilot briefs",
                   CopilotBrief.objects.filter(farmer=user).count()),
            metric("unsynced_changes", "Changes waiting to sync",
                   SyncMutation.objects.filter(
                       user=user, result_status__isnull=True).count(),
                   "queued on this device"),
        ],
        "focus": {
            "latest_recommendation": None if latest is None else {
                "crop": latest.recommended_crop,
                "confidence": _top_confidence(latest.top_recommendations),
                "model_version": latest.model_version,
                "created_at": latest.created_at,
            },
            "next_due_task": None if next_task is None else {
                "id": next_task.id,
                "title": next_task.title,
                "due_date": next_task.due_date,
                "status": next_task.status,
            },
        },
    }


@register(Role.BUYER)
def _buyer(user, today):
    from market_prices.models import MarketPrice
    from marketplace.models import ProduceListing
    from notifications.models import Notification
    from orders.models import Order

    listings = ProduceListing.objects.exclude(status=ProduceListing.Status.REMOVED)
    available = listings.filter(status=ProduceListing.Status.AVAILABLE)
    mine = Order.objects.filter(buyer=user)
    spend = mine.filter(status=Order.Status.COMPLETED).aggregate(s=Sum("total"))["s"]

    return {
        "metrics": [
            metric("available_listings", "Listings available now", available.count()),
            metric("sellers", "Sellers on the platform",
                   available.values("seller").distinct().count()),
            metric("my_orders", "My purchase requests", mine.count()),
            metric("pending_orders", "Waiting on the seller",
                   mine.filter(status=Order.Status.PENDING).count()),
            metric("accepted_orders", "Accepted, in progress",
                   mine.filter(status=Order.Status.ACCEPTED).count()),
            metric("completed_orders", "Completed purchases",
                   mine.filter(status=Order.Status.COMPLETED).count()),
            metric("total_spend", "Spent on completed orders", _money(spend)),
            metric("price_records", "Mandi prices on file",
                   MarketPrice.objects.count()),
            metric("unread_notifications", "Unread notifications",
                   Notification.objects.filter(user=user, is_read=False).count()),
        ],
        "focus": {
            "freshest_listings": [
                {
                    "id": row["id"],
                    "crop": row["crop_name"],
                    "quantity": float(row["quantity"]),
                    "unit": row["unit"],
                    "price_per_unit": float(row["price_per_unit"]),
                    "state": row["state"],
                }
                for row in available.order_by("-created_at").values(
                    "id", "crop_name", "quantity", "unit", "price_per_unit", "state"
                )[:5]
            ],
        },
    }


@register(Role.EQUIPMENT)
def _equipment_provider(user, today):
    from equipment.models import Booking, Equipment
    from notifications.models import Notification

    items = Equipment.objects.filter(owner=user)
    incoming = Booking.objects.filter(equipment__owner=user)
    confirmed = incoming.filter(
        status__in=[Booking.Status.APPROVED, Booking.Status.COMPLETED]
    )
    revenue = confirmed.filter(status=Booking.Status.COMPLETED).aggregate(
        s=Sum("quoted_total"))["s"]
    days = sum(booking.total_days for booking in confirmed.filter(
        status=Booking.Status.APPROVED))

    return {
        "metrics": [
            metric("items", "Machines listed", items.count()),
            metric("available_items", "Available today",
                   items.filter(status=Equipment.Status.AVAILABLE).count()),
            metric("maintenance_items", "Under maintenance",
                   items.filter(status=Equipment.Status.MAINTENANCE).count()),
            metric("requests", "Booking requests to decide",
                   incoming.filter(status=Booking.Status.REQUESTED).count(),
                   "approve or reject them from Bookings"),
            metric("active_bookings", "Out on rent now",
                   incoming.filter(
                       status=Booking.Status.APPROVED,
                       start_date__lte=today, end_date__gte=today).count()),
            metric("completed_bookings", "Completed rentals",
                   incoming.filter(status=Booking.Status.COMPLETED).count()),
            metric("rental_revenue", "Rental income completed", _money(revenue)),
            metric("committed_days", "Days committed (approved)", days),
            metric("unread_notifications", "Unread notifications",
                   Notification.objects.filter(user=user, is_read=False).count()),
        ],
        "focus": {
            "requests_waiting": [
                {
                    "id": row.id,
                    "equipment": row.equipment.name,
                    "renter": row.renter.username,
                    "start_date": row.start_date,
                    "end_date": row.end_date,
                    "quoted_total": float(row.quoted_total),
                }
                for row in incoming.filter(status=Booking.Status.REQUESTED)
                                   .select_related("equipment", "renter")
                                   .order_by("start_date")[:5]
            ],
        },
    }


@register(Role.EXPERT)
def _expert(user, today):
    from consultations.models import ConsultationRequest
    from community.models import Post, Reply
    from learning.models import Article
    from notifications.models import Notification

    open_states = list(ConsultationRequest.OPEN_STATUSES)
    mine = ConsultationRequest.objects.filter(assigned_to=user)
    unclaimed = ConsultationRequest.objects.filter(
        assigned_to__isnull=True, status__in=open_states)

    return {
        "metrics": [
            metric("queue_unclaimed", "Open questions nobody has claimed",
                   unclaimed.count()),
            metric("assigned_to_me", "Claimed by me",
                   mine.filter(status__in=open_states).count()),
            metric("answered", "Consultations completed",
                   mine.filter(status=ConsultationRequest.Status.COMPLETED).count()),
            metric("scheduled", "Scheduled, not yet done",
                   mine.filter(status=ConsultationRequest.Status.SCHEDULED).count()),
            metric("articles_published", "Articles published",
                   Article.objects.filter(author=user, published=True).count()),
            metric("articles_draft", "My drafts hidden from farmers",
                   Article.objects.filter(author=user, published=False).count()),
            metric("answers_written", "Community replies written",
                   Reply.objects.filter(author=user).count()),
            metric("questions_answered", "Answers the farmer accepted",
                   Reply.objects.filter(author=user, is_accepted_answer=True).count()),
            metric("unread_notifications", "Unread notifications",
                   Notification.objects.filter(user=user, is_read=False).count()),
        ],
        "focus": {
            "next_appointments": [
                {
                    "id": row.id,
                    "topic": row.topic,
                    "farmer": row.farmer.username,
                    "preferred_date": row.preferred_date,
                    "status": row.status,
                }
                for row in mine.filter(status__in=open_states).select_related(
                    "farmer").order_by("preferred_date")[:5]
            ],
        },
    }


@register(Role.ADMIN)
def _admin(user, today):
    from assistant.models import Message
    from audit.services import summary as audit_summary
    from community.models import Post
    from consultations.models import ConsultationRequest
    from copilot.models import CopilotBrief
    from cooperatives.models import BulkPurchaseRequest, BulkSaleListing, Cooperative, CooperativeMember
    from equipment.models import Booking, Equipment
    from field_operations.models import CropObservation, FieldVisit, FollowUpTask
    from insurance.models import InsuranceClaim, InsurancePolicy
    from insurance.services import OPEN_CLAIM_STATUSES
    from logistics.models import TransportRequest, Vehicle
    from marketplace.models import ProduceListing
    from notifications.models import Notification
    from offline.models import SyncBatch, SyncMutation
    from orders.models import Order
    from planning.models import RiskFlag, SeasonPlan
    from support.models import Ticket
    from traceability.models import BatchScan, ProduceBatch
    from warehouse.models import StorageBooking, StorageFacility
    from accounts.models import UserRole

    grants = UserRole.objects.values("role").annotate(n=Count("id"))
    per_role = {row["role"]: row["n"] for row in grants}
    ai = Message.objects.filter(role=Message.Role.ASSISTANT).aggregate(
        total=Count("id"),
        ai=Count("id", filter=Q(mode=Message.Mode.AI)),
        fallback=Count("id", filter=Q(mode=Message.Mode.FALLBACK)),
    )
    answered = ConsultationRequest.objects.filter(
        status=ConsultationRequest.Status.COMPLETED).count()
    requested = ConsultationRequest.objects.count()
    on_the_road = TransportRequest.objects.filter(
        status__in=[TransportRequest.Status.ACCEPTED, TransportRequest.Status.IN_TRANSIT])
    occupying = StorageBooking.objects.filter(
        status__in=[StorageBooking.Status.APPROVED, StorageBooking.Status.STORED])
    audit = audit_summary(days=30)

    return {
        "metrics": [
            metric("users", "Accounts", User.objects.count()),
            metric("role_farmer", "Farmer grants", per_role.get(Role.FARMER, 0)),
            metric("role_buyer", "Buyer grants", per_role.get(Role.BUYER, 0)),
            metric("role_equipment", "Provider grants", per_role.get(Role.EQUIPMENT, 0)),
            metric("role_transporter", "Transporter grants", per_role.get(Role.TRANSPORTER, 0)),
            metric("role_warehouse", "Warehouse grants", per_role.get(Role.WAREHOUSE, 0)),
            metric("role_cooperative", "Cooperative grants", per_role.get(Role.COOPERATIVE, 0)),
            metric("role_field_officer", "Field officer grants",
                   per_role.get(Role.FIELD_OFFICER, 0)),
            metric("role_support", "Support staff grants", per_role.get(Role.SUPPORT, 0)),
            metric("role_expert", "Expert grants", per_role.get(Role.EXPERT, 0)),
            metric("role_admin", "Administrator grants", per_role.get(Role.ADMIN, 0)),
            metric("pending_verifications", "Grants awaiting verification",
                   UserRole.objects.filter(is_approved=False).count(),
                   "approve them in Django admin"),
            metric("listings", "Produce listings", ProduceListing.objects.count()),
            metric("orders", "Orders placed", Order.objects.count()),
            metric("order_value", "Value of completed orders",
                   _money(Order.objects.filter(status=Order.Status.COMPLETED)
                          .aggregate(s=Sum("total"))["s"])),
            metric("equipment_items", "Machines listed", Equipment.objects.count()),
            metric("bookings", "Equipment bookings", Booking.objects.count()),
            metric("vehicles", "Transport vehicles", Vehicle.objects.count()),
            metric("trips", "Transport trips", TransportRequest.objects.count()),
            metric("trips_on_road", "Trips accepted or moving", on_the_road.count()),
            metric("storage_facilities", "Storage sites", StorageFacility.objects.count()),
            metric("deposits_stored", "Loads sitting in storage", occupying.count()),
            metric("societies", "Cooperative societies", Cooperative.objects.count()),
            metric("society_members", "Approved members",
                   CooperativeMember.objects.filter(
                       status=CooperativeMember.Status.APPROVED).count()),
            metric("bulk_purchases", "Bulk input asks", BulkPurchaseRequest.objects.count()),
            metric("bulk_sales", "Bulk sale offers", BulkSaleListing.objects.count()),
            metric("field_visits", "Field visits booked", FieldVisit.objects.count()),
            metric("visits_done", "Field visits completed",
                   FieldVisit.objects.filter(status=FieldVisit.Status.COMPLETED).count()),
            metric("crop_observations", "Crop observations", CropObservation.objects.count()),
            metric("open_follow_ups", "Follow-up tasks still open",
                   FollowUpTask.objects.exclude(
                       status__in=[FollowUpTask.Status.DONE,
                                   FollowUpTask.Status.CANCELLED]).count()),
            metric("support_tickets", "Support tickets", Ticket.objects.count()),
            metric("unassigned_tickets", "Tickets nobody has picked up",
                   Ticket.objects.filter(assignee__isnull=True).exclude(
                       status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED]).count()),
            metric("urgent_tickets", "Urgent tickets not finished",
                   Ticket.objects.filter(priority=Ticket.Priority.URGENT).exclude(
                       status__in=[Ticket.Status.RESOLVED, Ticket.Status.CLOSED]).count()),
            metric("unread_notifications", "Notifications queued",
                   Notification.objects.count()),
            metric("insurance_policies", "Crop insurance policies",
                   InsurancePolicy.objects.count()),
            metric("insurance_claims_open", "Insurance claims awaiting a decision",
                   # The same list the claim pages and `insurance/summary/` use: a draft is not
                   # filed yet, so an administrator cannot settle or decline it either.
                   InsuranceClaim.objects.filter(
                       status__in=OPEN_CLAIM_STATUSES).count(),
                   "settle or decline them on the claim page"),
            metric("insurance_paid_out", "Settled claim payouts",
                   _money(InsuranceClaim.objects.filter(
                       status=InsuranceClaim.Status.SETTLED)
                       .aggregate(s=Sum("settlement_amount"))["s"])),
            metric("trace_batches", "Traceable lots recorded", ProduceBatch.objects.count()),
            metric("trace_published", "Traceable lots a buyer can scan",
                   ProduceBatch.objects.filter(status=ProduceBatch.Status.PUBLISHED).count()),
            metric("trace_scans", "Public verifications opened", BatchScan.objects.count(),
                   "count only - scanner identities are not shown here"),
            metric("season_plans", "Season risk & yield plans", SeasonPlan.objects.count()),
            metric("risk_flags_open", "Open risk flags across the platform",
                   RiskFlag.objects.filter(status=RiskFlag.Status.OPEN).count()),
            metric("copilot_briefs", "Copilot briefs saved", CopilotBrief.objects.count()),
            metric("sync_batches", "Offline sync batches", SyncBatch.objects.count()),
            metric("unsynced_mutations", "Queued changes not yet applied",
                   SyncMutation.objects.filter(result_status__isnull=True).count()),
            metric("audit_events", "Trail events (30 days)", audit["events"],
                   "sign-ins, workspace switches, grants"),
            metric("audit_failed_logins", "Failed sign-ins (30 days)",
                   audit["failed_sign_ins"]),
            metric("audit_denied", "Workspace refusals (30 days)",
                   audit["workspace_denied"],
                   "someone asked for a dashboard they do not hold"),
            metric("audit_privileged", "Privilege changes (30 days)",
                   audit["privileged_actions"],
                   "grants, revokes and refusals"),
            metric("consultations", "Consultation requests", requested),
            metric("consultations_answered", "Consultations answered", answered),
            metric("community_posts", "Community posts", Post.objects.count()),
            metric("ai_answers", "AI assistant replies", ai["ai"] or 0),
            metric("fallback_answers", "Offline knowledge-base replies",
                   ai["fallback"] or 0,
                   "no AI key configured, or the provider failed"),
        ],
        "focus": {
            "ai_fallback_share": round(
                (ai["fallback"] or 0) * 100 / ai["total"], 1) if ai["total"] else None,
            "admin_links": [
                {"label": "Users, roles and verifications",
                 "url": "/django/admin/accounts/userrole/"},
                {"label": "Accounts", "url": "/django/admin/auth/user/"},
                {"label": "Produce listings", "url": "/django/admin/marketplace/producelisting/"},
                {"label": "Orders", "url": "/django/admin/orders/order/"},
                {"label": "Equipment and bookings",
                 "url": "/django/admin/equipment/booking/"},
                {"label": "Vehicles and transport trips",
                 "url": "/django/admin/logistics/transportrequest/"},
                {"label": "Storage sites and deposits",
                 "url": "/django/admin/warehouse/storagebooking/"},
                {"label": "Cooperatives, members and bulk trades",
                 "url": "/django/admin/cooperatives/cooperative/"},
                {"label": "Field visits, observations and follow-ups",
                 "url": "/django/admin/field_operations/fieldvisit/"},
                {"label": "Support tickets and messages",
                 "url": "/django/admin/support/ticket/"},
                {"label": "Consultation requests",
                 "url": "/django/admin/consultations/consultationrequest/"},
                {"label": "Assistant messages (AI usage)",
                 "url": "/django/admin/assistant/message/"},
                {"label": "Insurance policies",
                 "url": "/django/admin/insurance/insurancepolicy/"},
                {"label": "Insurance claims and decisions",
                 "url": "/django/admin/insurance/insuranceclaim/"},
                {"label": "Traceable lots and public codes",
                 "url": "/django/admin/traceability/producebatch/"},
                {"label": "Season plans, harvest entries and risk flags",
                 "url": "/django/admin/planning/seasonplan/"},
                {"label": "Copilot brief snapshots",
                 "url": "/django/admin/copilot/copilotbrief/"},
                {"label": "Offline sync ledger",
                 "url": "/django/admin/offline/syncbatch/"},
            ],
        },
    }


def build_dashboard(user, role=None):
    """Aggregates for one workspace the user holds. Raises ValueError when they don't."""
    today = timezone.localdate()
    requested = role or workspace_for(user)
    if requested not in approved_roles(user):
        raise ValueError(f"You do not hold the {requested} workspace.")
    builder = BUILDERS.get(requested)
    if builder is None:
        raise ValueError(f"The {requested} workspace has no dashboard built yet.")
    payload = builder(user, today)
    return {
        "role": requested,
        "role_label": Role(requested).label,
        "held_roles": approved_roles(user),
        "generated_at": timezone.localtime(),
        "source": "this installation's SQLite database",
        **payload,
    }
