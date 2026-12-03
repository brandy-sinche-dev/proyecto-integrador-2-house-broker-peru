"""ASGI config for config project with Django Channels WebSocket routing."""

import os

from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

django_asgi_app = get_asgi_application()

from apps.conversations.middleware import JWTWebSocketMiddleware  # noqa: E402
from apps.conversations.routing import websocket_urlpatterns as conv_ws  # noqa: E402
from apps.notifications.routing import websocket_urlpatterns as notif_ws  # noqa: E402

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": JWTWebSocketMiddleware(
            URLRouter([*conv_ws, *notif_ws])
        ),
    }
)
