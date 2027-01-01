"""Reports API (Feature 22).

GET-only, farmer-scoped live report generation plus an audited run list.
Each generation writes a ReportRun row (audit trail). Reports contain ONLY
the requesting farmer's rows - permission scoping is enforced here and again
inside the builder functions.
"""
from rest_framework import viewsets
from rest_framework.negotiation import BaseContentNegotiation
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from analytics import services as analytics_services
from reports.models import ReportRun
from reports.renderers import render_csv, render_pdf
from reports.serializers import ReportRunSerializer
from reports.services import crop_performance, farm_summary, financial_ledger, period_label

CONTENT_TYPES = {"csv": "text/csv", "pdf": "application/pdf"}


class RawOutputNegotiation(BaseContentNegotiation):
    """Report views return raw HttpResponse bytes, so DRF's renderer selection
    is irrelevant. The `?format=csv|pdf` query param would otherwise collide
    with DRF's built-in URL_FORMAT_OVERRIDE and raise 404/406; ignoring it
    here lets `format` be a pure application-level parameter."""

    def select_parser(self, request, parsers):
        return parsers[0]

    def select_renderer(self, request, renderers, format_suffix=None):
        return (renderers[0], renderers[0].media_type)


class ReportRunViewSet(viewsets.ReadOnlyModelViewSet):
    """Audit trail list: the requester's own report runs, paginated."""

    serializer_class = ReportRunSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = ReportRun.objects.filter(farmer=self.request.user)
        rt = self.request.query_params.get("report_type")
        if rt:
            qs = qs.filter(report_type=rt)
        fmt = self.request.query_params.get("format")
        if fmt:
            qs = qs.filter(format=fmt)
        return qs


class BaseReportView(APIView):
    permission_classes = [IsAuthenticated]
    content_negotiation_class = RawOutputNegotiation
    report_type = None

    def _params(self, request):
        fmt = (request.query_params.get("format") or "csv").lower()
        if fmt not in CONTENT_TYPES:
            fmt = "csv"
        date_from = analytics_services.parse_date(request.query_params.get("date_from"))
        date_to = analytics_services.parse_date(request.query_params.get("date_to"))
        return fmt, date_from, date_to

    def _build(self, farmer, date_from, date_to, request):  # pragma: no cover - overridden
        raise NotImplementedError

    def _filename(self, fmt, slug):
        return f"agrisathi_{slug}.{fmt}"

    def get(self, request):
        from django.utils import timezone
        fmt, date_from, date_to = self._params(request)
        report = self._build(request.user, date_from, date_to, request)
        generated_at = timezone.now()
        period = period_label(date_from, date_to)
        slug = self.report_type
        if fmt == "pdf":
            content = render_pdf(report, generated_at, request.user.username, period)
        else:
            content = render_csv(report, generated_at, request.user.username, period).encode("utf-8")

        ReportRun.objects.create(
            farmer=request.user,
            report_type=self.report_type,
            params={
                "format": fmt,
                "date_from": date_from.isoformat() if date_from else None,
                "date_to": date_to.isoformat() if date_to else None,
                "farm": request.query_params.get("farm"),
            },
            format=fmt,
            row_count=len(report.rows),
        )

        from django.http import HttpResponse
        response = HttpResponse(content, content_type=CONTENT_TYPES[fmt])
        response["Content-Disposition"] = f'attachment; filename="{self._filename(fmt, slug)}"'
        return response


class FarmSummaryReportView(BaseReportView):
    report_type = ReportRun.ReportType.FARM_SUMMARY

    def _build(self, farmer, date_from, date_to, request):
        return farm_summary(farmer, date_from, date_to)


class FinancialReportView(BaseReportView):
    report_type = ReportRun.ReportType.FINANCIAL

    def _build(self, farmer, date_from, date_to, request):
        farm = request.query_params.get("farm") or None
        return financial_ledger(farmer, date_from, date_to, farm)


class CropPerformanceReportView(BaseReportView):
    report_type = ReportRun.ReportType.CROP_PERFORMANCE

    def _build(self, farmer, date_from, date_to, request):
        return crop_performance(farmer, date_from, date_to)
