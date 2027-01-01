from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from core.exceptions import api_error_response
from core.permissions import IsBuyer, IsFarmer, IsOwner
from marketplace.models import ListingInquiry, ListingReview, ProduceListing
from marketplace.serializers import (
    ListingInquirySerializer,
    ListingReviewSerializer,
    ProduceListingSerializer,
)
from notifications.services import notify

ORDERING_FIELDS = {"price_per_unit", "created_at", "quantity", "harvest_date", "updated_at"}


class ProduceListingViewSet(viewsets.ModelViewSet):
    """Produce marketplace. List/retrieve are PUBLIC (AllowAny);
    create/update/delete require auth and ownership (core.IsOwner via the
    `farmer` alias on `seller`)."""

    serializer_class = ProduceListingSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action in ("update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsOwner()]
        return [IsAuthenticated(), IsFarmer()]

    def get_queryset(self):
        params = self.request.query_params
        qs = ProduceListing.objects.select_related("seller").annotate(
            review_average=Avg("reviews__rating"),
            review_total=Count("reviews", distinct=True),
        )
        # Removed listings are only visible to their own seller.
        if self.request.user.is_authenticated:
            qs = qs.filter(
                ~Q(status=ProduceListing.Status.REMOVED)
                | Q(status=ProduceListing.Status.REMOVED, seller=self.request.user)
            )
        else:
            qs = qs.exclude(status=ProduceListing.Status.REMOVED)

        crop = params.get("crop")
        if crop:
            qs = qs.filter(crop_name__iexact=crop)
        status_param = params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        state = params.get("state")
        if state:
            qs = qs.filter(state__iexact=state)
        location = params.get("location")
        if location:
            qs = qs.filter(location__icontains=location)
        search = params.get("search")
        if search:
            qs = qs.filter(
                Q(crop_name__icontains=search)
                | Q(variety__icontains=search)
                | Q(description__icontains=search)
                | Q(location__icontains=search)
            )
        ordering = params.get("ordering", "")
        for token in ordering.split(","):
            if token.lstrip("-") in ORDERING_FIELDS:
                return qs.order_by(token)
        return qs.order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(seller=self.request.user)


class InquiryViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                     mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Buyer questions and seller answers, visible only to the two participants."""

    serializer_class = ListingInquirySerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), IsBuyer()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        qs = ListingInquiry.objects.filter(
            Q(buyer=user) | Q(seller=user)
        ).select_related("listing", "buyer", "seller")
        params = self.request.query_params
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("listing"):
            qs = qs.filter(listing_id=params["listing"])
        if params.get("role") == "seller":
            qs = qs.filter(seller=user)
        elif params.get("role") == "buyer":
            qs = qs.filter(buyer=user)
        return qs

    def perform_create(self, serializer):
        inquiry = serializer.save()
        notify(
            inquiry.seller,
            title=f"New question about {inquiry.listing.crop_name}",
            message=f"{inquiry.buyer.username} asked: {inquiry.message[:160]}",
            category="marketplace",
            link="/my-listings",
        )

    @action(detail=True, methods=["post"])
    def reply(self, request, pk=None):
        inquiry = self.get_object()
        if inquiry.seller_id != request.user.id:
            return api_error_response(
                "not_your_inquiry",
                "Only the seller on this listing can answer this question.",
                status_code=403,
            )
        text = (request.data.get("reply") or "").strip()
        if len(text) < 2:
            return api_error_response(
                "reply_required", "Write an answer before sending.", status_code=400)
        inquiry.reply = text
        inquiry.replied_at = timezone.now()
        inquiry.status = ListingInquiry.Status.ANSWERED
        inquiry.save(update_fields=["reply", "replied_at", "status", "updated_at"])
        notify(
            inquiry.buyer,
            title=f"{inquiry.seller.username} answered your question",
            message=text[:200],
            category="marketplace",
            link="/marketplace",
        )
        return Response(ListingInquirySerializer(inquiry, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        inquiry = self.get_object()
        if request.user.id not in (inquiry.buyer_id, inquiry.seller_id):
            return api_error_response("not_found", "Inquiry not found.", status_code=404)
        inquiry.status = ListingInquiry.Status.CLOSED
        inquiry.save(update_fields=["status", "updated_at"])
        return Response(ListingInquirySerializer(inquiry, context={"request": request}).data)


class ReviewViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                    mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Reviews for completed orders. Anyone signed in may read them."""

    serializer_class = ListingReviewSerializer
    permission_classes = [IsAuthenticated]

    def get_permissions(self):
        if self.action == "create":
            return [IsAuthenticated(), IsBuyer()]
        return super().get_permissions()

    def get_queryset(self):
        qs = ListingReview.objects.select_related("listing", "buyer", "seller", "order")
        params = self.request.query_params
        if params.get("listing"):
            qs = qs.filter(listing_id=params["listing"])
        if params.get("seller"):
            qs = qs.filter(seller_id=params["seller"])
        if params.get("mine") in ("1", "true", "yes"):
            qs = qs.filter(buyer=self.request.user)
        return qs

    def perform_create(self, serializer):
        review = serializer.save()
        notify(
            review.seller,
            title=f"New {review.rating}-star review",
            message=f"{review.buyer.username} reviewed order #{review.order_id}.",
            category="marketplace",
            link="/provider",
        )

    @action(detail=True, methods=["post"])
    def reply(self, request, pk=None):
        review = self.get_object()
        if review.seller_id != request.user.id:
            return api_error_response(
                "not_your_review",
                "Only the seller can reply to this review.",
                status_code=403,
            )
        text = (request.data.get("reply") or "").strip()
        if not text:
            return api_error_response(
                "reply_required", "Write a reply before sending.", status_code=400)
        review.seller_reply = text[:2000]
        review.save(update_fields=["seller_reply", "updated_at"])
        return Response(ListingReviewSerializer(review, context={"request": request}).data)
