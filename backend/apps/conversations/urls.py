from django.urls import path

from .views import (
    AdminAgentsPresenceView,
    AdminConversationsAuditView,
    AdminFlagMessageView,
    AgentConversationAcceptView,
    AgentConversationCloseView,
    ConversationDetailView,
    ConversationHandoffCancelView,
    ConversationHandoffView,
    ConversationListCreateView,
    ConversationMessagesView,
    ConversationReadView,
    PresenceHeartbeatView,
)

urlpatterns = [
    path("conversations", ConversationListCreateView.as_view(), name="conversation-list"),
    path("conversations/<str:id>", ConversationDetailView.as_view(), name="conversation-detail"),
    path("conversations/<str:id>/messages", ConversationMessagesView.as_view(), name="conversation-messages"),
    path("conversations/<str:id>/read", ConversationReadView.as_view(), name="conversation-read"),
    path("conversations/<str:id>/handoff", ConversationHandoffView.as_view(), name="conversation-handoff"),
    path("conversations/<str:id>/handoff/cancel", ConversationHandoffCancelView.as_view(), name="conversation-handoff-cancel"),
    path("agent/conversations/<str:id>/accept", AgentConversationAcceptView.as_view(), name="agent-conversation-accept"),
    path("agent/conversations/<str:id>/close", AgentConversationCloseView.as_view(), name="agent-conversation-close"),
    path("presence/heartbeat", PresenceHeartbeatView.as_view(), name="presence-heartbeat"),
    path("admin/agents/presence", AdminAgentsPresenceView.as_view(), name="admin-agents-presence"),
    path("admin/conversations", AdminConversationsAuditView.as_view(), name="admin-conversations"),
    path("admin/conversations/messages/<str:message_id>/flag", AdminFlagMessageView.as_view(), name="admin-flag-message"),
]
