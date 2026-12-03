from django.urls import path

from .views import (
    AdminAIMonitoringView,
    AdminAuditLogView,
    AdminDashboardView,
    AdminReportsExportView,
    AdminReportsView,
)

urlpatterns = [
    path("admin/dashboard", AdminDashboardView.as_view(), name="admin-dashboard"),
    path("admin/reports", AdminReportsView.as_view(), name="admin-reports"),
    path("admin/reports/export", AdminReportsExportView.as_view(), name="admin-reports-export"),
    path("admin/audit", AdminAuditLogView.as_view(), name="admin-audit"),
    path("admin/ai-monitoring", AdminAIMonitoringView.as_view(), name="admin-ai-monitoring"),
]
