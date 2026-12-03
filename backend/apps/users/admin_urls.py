from django.urls import path

from .views import (
    AdminUserListCreateView,
    AdminUserStatusView,
    AgentDirectoryView,
)

urlpatterns = [
    path("admin/users", AdminUserListCreateView.as_view(), name="admin-users"),
    path("admin/users/<str:id>/status", AdminUserStatusView.as_view(), name="admin-user-status"),
    path("agents", AgentDirectoryView.as_view(), name="agent-directory"),
]
