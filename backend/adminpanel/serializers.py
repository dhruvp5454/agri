"""Response shapes for the admin endpoints.

Each serializer lists its fields on purpose. `fields = "__all__"` on these tables would
leak a password hash, a buyer's message text or an uploaded photo path, and the omission
would be invisible until someone read the JSON.
"""
from __future__ import annotations

from rest_framework import serializers

from accounts.models import FarmerProfile
from adminpanel.models import VerificationDecision
from equipment.models import Booking
from marketplace.models import ProduceListing
from orders.models import Order
from support.models import Ticket


class AccountRowSerializer(serializers.Serializer):
    """Flat row built from `accounts.services` output, for the user table.

    The object handed in is a `User`, so every source is written from there.
    """

    id = serializers.IntegerField(source="pk")
    username = serializers.CharField()
    email = serializers.CharField()
    date_joined = serializers.DateTimeField()
    last_login = serializers.DateTimeField()
    is_active = serializers.BooleanField()
    is_superuser = serializers.BooleanField()
    full_name = serializers.CharField(source="profile.full_name")
    phone = serializers.CharField(source="profile.phone")
    location = serializers.CharField(source="profile.location")
    region = serializers.CharField(source="profile.state")
    preferred_language = serializers.CharField(source="profile.preferred_language")
    account_state = serializers.ChoiceField(source="profile.account_state",
                                            choices=FarmerProfile.AccountState.choices)
    account_state_reason = serializers.CharField(source="profile.account_state_reason")
    account_state_changed_at = serializers.DateTimeField(
        source="profile.account_state_changed_at")
    profile_completion = serializers.IntegerField(source="profile.completion_percent")
    active_role = serializers.CharField(source="profile.active_role")
    roles = serializers.SerializerMethodField()

    def get_roles(self, user) -> list[dict]:
        """Every workspace on the account, read from the prefetch cache.

        Deliberately not an annotated count: filtering the queryset by workspace would make
        the annotation mean "matching grants" while the row claims to show all of them.
        """
        return [
            {
                "id": grant.pk,
                "role": grant.role,
                "role_label": grant.get_role_display(),
                "is_approved": grant.is_approved,
                "expired": grant.expired,
                "verified_at": grant.verified_at,
                "expires_at": grant.expires_at,
            }
            for grant in user.role_grants.all()
        ]


class ListingRowSerializer(serializers.ModelSerializer):
    """Marketplace row for an administrator: identity and volume, no seller contact details."""

    seller_username = serializers.CharField(source="seller.username", read_only=True)
    order_count = serializers.IntegerField(read_only=True)
    order_value = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = ProduceListing
        fields = ["id", "crop_name", "variety", "quantity", "unit", "price_per_unit",
                  "location", "state", "status", "harvest_date", "created_at",
                  "seller_username", "order_count", "order_value"]


class OrderRowSerializer(serializers.ModelSerializer):
    """Order row. `buyer_message` is withheld - an administrator arbitrates on the record."""

    class Meta:
        model = Order
        fields = ["id", "listing", "crop_name", "buyer_username", "seller_username",
                  "quantity", "unit", "agreed_unit_price", "total", "status",
                  "created_at", "updated_at"]

    crop_name = serializers.CharField(source="listing.crop_name", read_only=True)
    unit = serializers.CharField(source="listing.unit", read_only=True)
    buyer_username = serializers.CharField(source="buyer.username", read_only=True)
    seller_username = serializers.CharField(source="seller.username", read_only=True)


class BookingRowSerializer(serializers.ModelSerializer):
    """Rental row, with both parties and the machine's owner."""

    class Meta:
        model = Booking
        fields = ["id", "equipment", "equipment_name", "equipment_owner", "renter_username",
                  "start_date", "end_date", "days", "quoted_total", "status", "created_at"]

    equipment_name = serializers.CharField(source="equipment.name", read_only=True)
    equipment_owner = serializers.CharField(source="equipment.owner.username", read_only=True)
    renter_username = serializers.CharField(source="renter.username", read_only=True)
    days = serializers.IntegerField(source="total_days", read_only=True)


class DisputeRowSerializer(serializers.ModelSerializer):
    """A complaint about a trade. The description stays in the ticket page itself."""

    class Meta:
        model = Ticket
        fields = ["id", "code", "title", "category", "priority", "status", "reference",
                  "requester_username", "assignee_username", "created_at", "updated_at"]

    requester_username = serializers.CharField(source="requester.username", read_only=True)
    assignee_username = serializers.SerializerMethodField()

    def get_assignee_username(self, ticket) -> str:
        return ticket.assignee.username if ticket.assignee else ""


class VerificationDecisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = VerificationDecision
        fields = ["id", "grant", "username_snapshot", "role_snapshot", "decision",
                  "decision_display", "reason", "expires_on", "decided_by_label",
                  "created_at"]

    decision_display = serializers.CharField(source="get_decision_display", read_only=True)
