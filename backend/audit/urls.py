"""Audit trail routes - all admin-workspace only."""
from django.urls import path

from audit.views import AuditActionView, AuditAdminLogView, AuditEventView, AuditSummaryView

urlpatterns = [
    path("audit/events/", AuditEventView.as_view(), name="audit-events"),
    path("audit/summary/", AuditSummaryView.as_view(), name="audit-summary"),
    path("audit/actions/", AuditActionView.as_view(), name="audit-actions"),
    path("audit/admin-log/", AuditAdminLogView.as_view(), name="audit-admin-log"),
]
