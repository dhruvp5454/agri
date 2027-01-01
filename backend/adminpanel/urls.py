"""Admin control-room routes, all under `/api/v1/admin/`.

Django's own admin site is mounted separately at `/django/admin/`, so this namespace does
not collide with it: the two are different surfaces over the same database.
"""
from django.urls import path

from adminpanel.views import (
    AdminAiAlertsView,
    AdminAiHealthView,
    AdminAnalyticsExportView,
    AdminAnalyticsView,
    AdminBookingActionView,
    AdminBookingListView,
    AdminDeletionDecisionView,
    AdminDeletionRequestListView,
    AdminDisputeListView,
    AdminListingActionView,
    AdminListingListView,
    AdminMarketplaceSummaryView,
    AdminMeView,
    AdminOptionsView,
    AdminOrderActionView,
    AdminOrderListView,
    AdminTierAssignView,
    AdminTierListView,
    AdminUserDetailView,
    AdminUserListView,
    AdminUserRoleGrantView,
    AdminUserRoleRevokeView,
    AdminUserStateView,
    VerificationDecideView,
    VerificationHistoryView,
    VerificationPendingView,
)

urlpatterns = [
    path("admin/me/", AdminMeView.as_view(), name="admin-me"),
    path("admin/options/", AdminOptionsView.as_view(), name="admin-options"),

    path("admin/users/", AdminUserListView.as_view(), name="admin-users"),
    path("admin/users/<int:pk>/", AdminUserDetailView.as_view(), name="admin-user-detail"),
    path("admin/users/<int:pk>/state/", AdminUserStateView.as_view(), name="admin-user-state"),
    path("admin/users/<int:pk>/roles/grant/", AdminUserRoleGrantView.as_view(),
         name="admin-user-grant"),
    path("admin/users/<int:pk>/roles/revoke/", AdminUserRoleRevokeView.as_view(),
         name="admin-user-revoke"),

    path("admin/deletion-requests/", AdminDeletionRequestListView.as_view(),
         name="admin-deletion-requests"),
    path("admin/deletion-requests/<int:pk>/decide/", AdminDeletionDecisionView.as_view(),
         name="admin-deletion-decision"),

    path("admin/tiers/", AdminTierListView.as_view(), name="admin-tiers"),
    path("admin/users/<int:pk>/tier/", AdminTierAssignView.as_view(), name="admin-user-tier"),

    path("admin/verifications/pending/", VerificationPendingView.as_view(),
         name="admin-verifications-pending"),
    path("admin/verifications/<int:grant_id>/decide/", VerificationDecideView.as_view(),
         name="admin-verification-decide"),
    path("admin/verifications/history/", VerificationHistoryView.as_view(),
         name="admin-verifications-history"),

    path("admin/marketplace/summary/", AdminMarketplaceSummaryView.as_view(),
         name="admin-marketplace-summary"),
    path("admin/marketplace/listings/", AdminListingListView.as_view(),
         name="admin-marketplace-listings"),
    path("admin/marketplace/listings/<int:pk>/", AdminListingActionView.as_view(),
         name="admin-marketplace-listing-action"),
    path("admin/marketplace/orders/", AdminOrderListView.as_view(),
         name="admin-marketplace-orders"),
    path("admin/marketplace/orders/<int:pk>/cancel/", AdminOrderActionView.as_view(),
         name="admin-marketplace-order-cancel"),
    path("admin/marketplace/bookings/", AdminBookingListView.as_view(),
         name="admin-marketplace-bookings"),
    path("admin/marketplace/bookings/<int:pk>/cancel/", AdminBookingActionView.as_view(),
         name="admin-marketplace-booking-cancel"),
    path("admin/marketplace/disputes/", AdminDisputeListView.as_view(),
         name="admin-marketplace-disputes"),

    path("admin/analytics/overview/", AdminAnalyticsView.as_view(),
         name="admin-analytics-overview"),
    path("admin/analytics/export/", AdminAnalyticsExportView.as_view(),
         name="admin-analytics-export"),

    path("admin/ai/health/", AdminAiHealthView.as_view(), name="admin-ai-health"),
    path("admin/ai/alerts/", AdminAiAlertsView.as_view(), name="admin-ai-alerts"),
]
