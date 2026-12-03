"""Servicio de presencia en vivo (HU-SEC-04) con Redis TTL y respaldo en memoria."""

import os
import threading
import time
from django.contrib.auth import get_user_model

PRESENCE_ONLINE = "CONECTADO"
PRESENCE_AWAY = "AUSENTE"
PRESENCE_OFFLINE = "DESCONECTADO"
VALID_PRESENCE = {PRESENCE_ONLINE, PRESENCE_AWAY, PRESENCE_OFFLINE}

PRESENCE_TTL_SECONDS = 90

_LOCK = threading.Lock()
_MEMORY_STORE: dict[str, tuple[str, float]] = {}


def _get_redis_client():
    redis_url = os.environ.get("REDIS_URL")
    if not redis_url:
        return None
    try:
        import redis

        return redis.Redis.from_url(redis_url, decode_responses=True, socket_timeout=1)
    except Exception:
        return None


def set_user_presence(user_id, status_value: str = PRESENCE_ONLINE) -> str:
    status_norm = status_value if status_value in VALID_PRESENCE else PRESENCE_ONLINE
    key = f"hb:presence:{user_id}"

    client = _get_redis_client()
    if client is not None:
        try:
            if status_norm == PRESENCE_OFFLINE:
                client.delete(key)
            else:
                client.setex(key, PRESENCE_TTL_SECONDS, status_norm)
            return status_norm
        except Exception:
            pass

    with _LOCK:
        if status_norm == PRESENCE_OFFLINE:
            _MEMORY_STORE.pop(str(user_id), None)
        else:
            _MEMORY_STORE[str(user_id)] = (status_norm, time.time() + PRESENCE_TTL_SECONDS)
    return status_norm


def get_user_presence(user_id) -> str:
    key = f"hb:presence:{user_id}"
    client = _get_redis_client()
    if client is not None:
        try:
            val = client.get(key)
            return val if val in VALID_PRESENCE else PRESENCE_OFFLINE
        except Exception:
            pass

    with _LOCK:
        entry = _MEMORY_STORE.get(str(user_id))
        if not entry:
            return PRESENCE_OFFLINE
        val, expires_at = entry
        if time.time() > expires_at:
            _MEMORY_STORE.pop(str(user_id), None)
            return PRESENCE_OFFLINE
        return val


def get_agents_presence() -> list[dict]:
    from apps.users.models import Role

    User = get_user_model()
    agents = (
        User.objects.select_related("profile")
        .filter(profile__role__in=[Role.AGENTE, Role.ADMINISTRADOR])
        .order_by("id")
    )
    results = []
    for agent in agents:
        profile = getattr(agent, "profile", None)
        results.append(
            {
                "id": str(agent.pk),
                "full_name": getattr(profile, "full_name", "") or agent.get_full_name() or agent.email,
                "email": agent.email,
                "role": getattr(profile, "role", Role.AGENTE),
                "is_active": agent.is_active,
                "presence": get_user_presence(agent.pk),
                "last_login": agent.last_login.isoformat() if agent.last_login else None,
            }
        )
    return results
