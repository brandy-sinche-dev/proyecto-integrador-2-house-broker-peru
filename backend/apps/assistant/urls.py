from django.urls import path

from .views import (
    AIHandoffView,
    AIPreferencesView,
    AIRecommendationClickView,
    AIRecommendationsView,
    AssistantChatView,
)

urlpatterns = [
    path("ai/assistant/chat", AssistantChatView.as_view(), name="ai-assistant-chat"),
    path("ai/preferences", AIPreferencesView.as_view(), name="ai-preferences"),
    path("ai/recommendations", AIRecommendationsView.as_view(), name="ai-recommendations"),
    path("ai/recommendations/<str:id>/click", AIRecommendationClickView.as_view(), name="ai-recommendation-click"),
    path("ai/handoff", AIHandoffView.as_view(), name="ai-handoff"),
]
