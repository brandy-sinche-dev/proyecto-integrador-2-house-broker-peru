"""Servicios de emisión y lectura de notificaciones (HU-SEC-05)."""

import logging
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.utils import timezone

from .models import Notification, NotificationChannel

logger = logging.getLogger(__name__)


def serialize_notification(notification: Notification) -> dict:
    return {
        "id": str(notification.id),
        "type": notification.type,
        "channel": notification.channel,
        "subject": notification.subject,
        "body": notification.body,
        "context": notification.context or {},
        "appointment_id": notification.appointment_id,
        "conversation_id": notification.conversation_id,
        "property_id": notification.property_id,
        "is_read": notification.read_at is not None,
        "read_at": notification.read_at.isoformat() if notification.read_at else None,
        "created_at": notification.created_at.isoformat() if notification.created_at else timezone.now().isoformat(),
    }


def notify_user(
    *,
    user,
    notification_type: str,
    subject: str,
    body: str,
    context: dict | None = None,
    appointment_id: str | None = None,
    conversation_id: str | None = None,
    property_id: str | None = None,
    channel: str = NotificationChannel.IN_APP,
) -> Notification | None:
    """Crea una notificación persistente y la difunde por WebSocket si es posible."""
    if user is None or not getattr(user, "pk", None):
        return None

    notification = Notification.objects.create(
        user=user,
        type=notification_type,
        channel=channel,
        subject=subject[:200],
        body=body,
        context=context or {},
        appointment_id=str(appointment_id) if appointment_id else None,
        conversation_id=str(conversation_id) if conversation_id else None,
        property_id=str(property_id) if property_id else None,
    )

    try:
        layer = get_channel_layer()
        if layer is not None:
            async_to_sync(layer.group_send)(
                f"notifications_{user.pk}",
                {
                    "type": "notification.event",
                    "payload": serialize_notification(notification),
                },
            )
    except Exception:
        logger.debug("No se pudo difundir notificación WS para usuario %s", user.pk)

    return notification
