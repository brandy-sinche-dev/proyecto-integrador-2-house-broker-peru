"""Middleware ASGI para autenticar WebSockets vía ticket efímero o JWT."""

from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import AccessToken


@database_sync_to_async
def _resolve_user_from_ticket(ticket: str):
    if not ticket:
        return AnonymousUser()
    cache_key = f"ws_ticket:{ticket}"
    user_id = cache.get(cache_key)
    if not user_id:
        return AnonymousUser()
    cache.delete(cache_key)
    User = get_user_model()
    user = User.objects.select_related("profile").filter(pk=user_id, is_active=True).first()
    return user or AnonymousUser()


@database_sync_to_async
def _resolve_user_from_jwt(token_str: str):
    if not token_str:
        return AnonymousUser()
    try:
        token = AccessToken(token_str)
        user_id = token.get(api_settings.USER_ID_CLAIM)
        User = get_user_model()
        user = User.objects.select_related("profile").filter(pk=user_id, is_active=True).first()
        return user or AnonymousUser()
    except Exception:
        return AnonymousUser()


class JWTWebSocketMiddleware(BaseMiddleware):
    async def __call__(self, scope, receive, send):
        query_string = scope.get("query_string", b"").decode("utf-8")
        params = parse_qs(query_string)
        ticket = (params.get("ticket") or [""])[0]
        token = (params.get("token") or [""])[0]

        if not token:
            headers = dict(scope.get("headers") or [])
            auth_header = headers.get(b"authorization", b"").decode("utf-8")
            if auth_header.lower().startswith("bearer "):
                token = auth_header[7:].strip()

        if ticket:
            scope["user"] = await _resolve_user_from_ticket(ticket)
        elif token:
            scope["user"] = await _resolve_user_from_jwt(token)
        else:
            scope["user"] = AnonymousUser()

        return await super().__call__(scope, receive, send)
