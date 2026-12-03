from django.http import HttpResponse
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response

from apps.properties.permissions import IsAdminUser
from apps.properties.problems import ProblemResponseMixin

from .services import (
    build_admin_dashboard,
    build_admin_reports,
    build_ai_monitoring,
    export_reports_csv,
    list_audit_logs,
)


class AdminDashboardView(ProblemResponseMixin, APIView):
    """`GET /api/v1/admin/dashboard` (HU-CRM-05)."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response(build_admin_dashboard(), status=status.HTTP_200_OK)


class AdminReportsView(ProblemResponseMixin, APIView):
    """`GET /api/v1/admin/reports` (HU-CRM-05)."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response(build_admin_reports(), status=status.HTTP_200_OK)


class AdminReportsExportView(ProblemResponseMixin, APIView):
    """`GET /api/v1/admin/reports/export` — descarga CSV."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        csv_content = export_reports_csv()
        response = HttpResponse(csv_content, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="housebroker_reporte.csv"'
        return response


class AdminAuditLogView(ProblemResponseMixin, APIView):
    """`GET /api/v1/admin/audit` (HU-CRM-05, RNF-04)."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response({"results": list_audit_logs()}, status=status.HTTP_200_OK)


class AdminAIMonitoringView(ProblemResponseMixin, APIView):
    """`GET /api/v1/admin/ai-monitoring` (HU-AI-05)."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response(build_ai_monitoring(), status=status.HTTP_200_OK)
