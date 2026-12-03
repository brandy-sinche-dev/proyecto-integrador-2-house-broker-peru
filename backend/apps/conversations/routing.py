from django.urls import re_path

from .consumers import AgentQueueConsumer, ConversationConsumer

websocket_urlpatterns = [
    re_path(r"^ws/conversations/(?P<conversation_id>[0-9a-f-]+)/?$", ConversationConsumer.as_asgi()),
    re_path(r"^ws/agent/queue/?$", AgentQueueConsumer.as_asgi()),
]
