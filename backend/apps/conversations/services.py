"""Servicios de conversaciones en vivo, cola de derivación y auditoría (HU-SEC-03/06, HU-AI-04)."""

from __future__ import annotations

import logging
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.utils import timezone

from apps.notifications.models import NotificationType
from apps.notifications.services import notify_user
from apps.properties.permissions import ROLE_ADMIN, ROLE_AGENT, _role_of
from apps.properties.problems import ProblemError

from .models import (
    Conversation,
    ConversationMode,
    ConversationStatus,
    HandoffRequest,
    HandoffStatus,
    Message,
    SenderType,
)
from .presence import get_user_presence

logger = logging.getLogger(__name__)


def _broadcast(group: str, event_type: str, payload: dict) -> None:
    try:
        layer = get_channel_layer()
        if layer is not None:
            async_to_sync(layer.group_send)(
                group,
                {"type": event_type, "payload": payload},
            )
    except Exception:
        logger.debug("No se pudo emitir evento WS a %s", group)


def _user_ref(user) -> dict | None:
    if user is None:
        return None
    profile = getattr(user, "profile", None)
    full_name = getattr(profile, "full_name", "") or user.get_full_name() or user.email
    return {
        "id": str(user.pk),
        "full_name": full_name,
        "email": user.email,
        "role": getattr(profile, "role", None) or _role_of(user),
        "presence": get_user_presence(user.pk),
    }


def serialize_message(msg: Message) -> dict:
    return {
        "id": str(msg.id),
        "conversation_id": str(msg.conversation_id),
        "sender_id": str(msg.sender_id) if msg.sender_id else None,
        "sender_type": msg.sender_type,
        "sender_name": (
            getattr(getattr(msg.sender, "profile", None), "full_name", None)
            or (msg.sender.get_full_name() if msg.sender else None)
            or ("Asistente IA" if msg.sender_type == SenderType.BOT else "Sistema" if msg.sender_type == SenderType.SYSTEM else "Cliente")
        ),
        "content": msg.content,
        "attachments": msg.attachments or [],
        "metadata": msg.metadata or {},
        "is_flagged": msg.is_flagged,
        "flag_reason": msg.flag_reason,
        "delivered_at": msg.delivered_at.isoformat() if msg.delivered_at else None,
        "read_at": msg.read_at.isoformat() if msg.read_at else None,
        "created_at": msg.created_at.isoformat() if msg.created_at else timezone.now().isoformat(),
    }


def serialize_handoff(handoff: HandoffRequest | None) -> dict | None:
    if handoff is None:
        return None
    return {
        "id": str(handoff.id),
        "status": handoff.status,
        "summary": handoff.summary,
        "requested_at": handoff.requested_at.isoformat() if handoff.requested_at else None,
        "accepted_at": handoff.accepted_at.isoformat() if handoff.accepted_at else None,
        "wait_seconds": handoff.wait_seconds,
        "assigned_agent": _user_ref(handoff.assigned_agent),
        "accepted_by": _user_ref(handoff.accepted_by),
    }


def serialize_conversation(conv: Conversation, *, include_last_message: bool = True) -> dict:
    handoff = getattr(conv, "handoff_request", None)
    last_msg = conv.messages.order_by("-created_at", "-id").first() if include_last_message else None
    flagged_count = conv.messages.filter(is_flagged=True).count()
    return {
        "id": str(conv.id),
        "status": conv.status,
        "mode": conv.mode,
        "client": _user_ref(conv.client),
        "guest_session_id": conv.guest_session_id,
        "agent": _user_ref(conv.agent),
        "property_id": str(conv.property_id) if conv.property_id else None,
        "property_title": conv.property.title if conv.property_id else None,
        "unread_count_client": conv.unread_count_client,
        "unread_count_agent": conv.unread_count_agent,
        "flagged_messages_count": flagged_count,
        "last_message_at": conv.last_message_at.isoformat() if conv.last_message_at else None,
        "last_message": serialize_message(last_msg) if last_msg else None,
        "handoff": serialize_handoff(handoff),
        "created_at": conv.created_at.isoformat() if conv.created_at else None,
        "updated_at": conv.updated_at.isoformat() if conv.updated_at else None,
    }


def can_access_conversation(user, conv: Conversation, *, guest_session_id: str | None = None) -> bool:
    if user and user.is_authenticated:
        role = _role_of(user)
        if role == ROLE_ADMIN:
            return True
        if conv.client_id == user.pk:
            return True
        if role == ROLE_AGENT:
            return conv.agent_id == user.pk or conv.status == ConversationStatus.WAITING_AGENT
        return False
    return bool(guest_session_id and conv.guest_session_id == guest_session_id)


def get_or_create_active_conversation(*, client=None, guest_session_id: str | None = None, property_obj=None) -> Conversation:
    active_statuses = [
        ConversationStatus.BOT_ACTIVE,
        ConversationStatus.WAITING_AGENT,
        ConversationStatus.HUMAN_ACTIVE,
    ]
    qs = Conversation.objects.select_related("client__profile", "agent__profile", "property")
    if client is not None and client.is_authenticated:
        existing = qs.filter(client=client, status__in=active_statuses).first()
        if existing:
            if property_obj and existing.property_id is None:
                existing.property = property_obj
                existing.save(update_fields=["property", "updated_at"])
            return existing
        return Conversation.objects.create(
            client=client,
            property=property_obj,
            agent=property_obj.agent if property_obj and property_obj.agent_id else None,
            status=ConversationStatus.BOT_ACTIVE,
            mode=ConversationMode.VIRTUAL,
        )
    if guest_session_id:
        existing = qs.filter(guest_session_id=guest_session_id, status__in=active_statuses).first()
        if existing:
            return existing
    return Conversation.objects.create(
        guest_session_id=guest_session_id or None,
        property=property_obj,
        agent=property_obj.agent if property_obj and property_obj.agent_id else None,
        status=ConversationStatus.BOT_ACTIVE,
        mode=ConversationMode.VIRTUAL,
    )


@transaction.atomic
def append_message(
    *,
    conversation: Conversation,
    sender,
    sender_type: str,
    content: str,
    attachments: list | None = None,
    metadata: dict | None = None,
) -> Message:
    """Persiste el mensaje antes de difundirlo por Redis/Channels (§7.3)."""
    now = timezone.now()
    msg = Message.objects.create(
        conversation=conversation,
        sender=sender if sender and getattr(sender, "is_authenticated", False) else None,
        sender_type=sender_type,
        content=content,
        attachments=attachments or [],
        metadata=metadata or {},
        delivered_at=now,
    )
    conversation.last_message_at = now
    update_fields = ["last_message_at", "updated_at"]
    if sender_type == SenderType.CLIENT:
        conversation.unread_count_agent += 1
        update_fields.append("unread_count_agent")
    elif sender_type in (SenderType.AGENT, SenderType.BOT):
        conversation.unread_count_client += 1
        update_fields.append("unread_count_client")
    conversation.save(update_fields=update_fields)

    serialized = serialize_message(msg)
    _broadcast(f"conversation_{conversation.id}", "chat.message", serialized)

    if sender_type == SenderType.CLIENT and conversation.agent_id:
        notify_user(
            user=conversation.agent,
            notification_type=NotificationType.NEW_MESSAGE,
            subject="Nuevo mensaje de cliente",
            body=content[:140],
            conversation_id=str(conversation.id),
        )
    elif sender_type == SenderType.AGENT and conversation.client_id:
        notify_user(
            user=conversation.client,
            notification_type=NotificationType.NEW_MESSAGE,
            subject="Respuesta de tu asesor inmobiliario",
            body=content[:140],
            conversation_id=str(conversation.id),
        )
    return msg


def mark_messages_read(conversation: Conversation, reader_role: str) -> int:
    now = timezone.now()
    if reader_role in (ROLE_AGENT, ROLE_ADMIN):
        updated = conversation.messages.filter(sender_type=SenderType.CLIENT, read_at__isnull=True).update(read_at=now)
        if conversation.unread_count_agent:
            conversation.unread_count_agent = 0
            conversation.save(update_fields=["unread_count_agent", "updated_at"])
    else:
        updated = conversation.messages.filter(
            sender_type__in=[SenderType.AGENT, SenderType.BOT], read_at__isnull=True
        ).update(read_at=now)
        if conversation.unread_count_client:
            conversation.unread_count_client = 0
            conversation.save(update_fields=["unread_count_client", "updated_at"])

    _broadcast(
        f"conversation_{conversation.id}",
        "chat.read",
        {"conversation_id": str(conversation.id), "reader_role": reader_role, "read_at": now.isoformat()},
    )
    return updated


@transaction.atomic
def request_handoff(*, conversation: Conversation, requested_by=None, summary: str = "") -> HandoffRequest:
    if conversation.status == ConversationStatus.CLOSED:
        raise ProblemError(
            code="invalid_conversation_state",
            status_code=409,
            detail="La conversación ya está cerrada.",
        )

    assigned_agent = conversation.agent or (
        conversation.property.agent if conversation.property_id and conversation.property.agent_id else None
    )
    if assigned_agent is None:
        from django.contrib.auth import get_user_model
        from apps.users.models import Role

        User = get_user_model()
        assigned_agent = (
            User.objects.filter(profile__role=Role.AGENTE, is_active=True).order_by("id").first()
        )

    handoff, _ = HandoffRequest.objects.update_or_create(
        conversation=conversation,
        defaults={
            "requested_by": requested_by if requested_by and requested_by.is_authenticated else None,
            "assigned_agent": assigned_agent,
            "status": HandoffStatus.PENDING,
            "summary": summary or "El cliente solicitó atención directa de un asesor humano.",
            "accepted_by": None,
            "accepted_at": None,
            "wait_seconds": None,
        },
    )
    conversation.status = ConversationStatus.WAITING_AGENT
    conversation.mode = ConversationMode.HUMAN
    if assigned_agent and not conversation.agent_id:
        conversation.agent = assigned_agent
    conversation.save(update_fields=["status", "mode", "agent", "updated_at"])

    append_message(
        conversation=conversation,
        sender=None,
        sender_type=SenderType.SYSTEM,
        content="Un asesor inmobiliario se comunicará contigo en breve. Tu historial y preferencias se conservaron.",
    )

    payload = serialize_conversation(conversation)
    _broadcast("agent_queue", "queue.updated", payload)
    if assigned_agent:
        notify_user(
            user=assigned_agent,
            notification_type=NotificationType.HANDOFF_REQUESTED,
            subject="Cliente en espera de atención humana",
            body=handoff.summary[:160],
            conversation_id=str(conversation.id),
        )
    return handoff


@transaction.atomic
def cancel_handoff(conversation: Conversation) -> Conversation:
    handoff = getattr(conversation, "handoff_request", None)
    if handoff and handoff.status == HandoffStatus.PENDING:
        handoff.status = HandoffStatus.CANCELLED
        handoff.save(update_fields=["status"])
    conversation.status = ConversationStatus.BOT_ACTIVE
    conversation.mode = ConversationMode.VIRTUAL
    conversation.save(update_fields=["status", "mode", "updated_at"])
    payload = serialize_conversation(conversation)
    _broadcast("agent_queue", "queue.updated", payload)
    return conversation


@transaction.atomic
def accept_conversation(*, conversation: Conversation, agent) -> Conversation:
    if conversation.status == ConversationStatus.CLOSED:
        raise ProblemError(
            code="invalid_conversation_state",
            status_code=409,
            detail="No se puede tomar una conversación cerrada.",
        )
    now = timezone.now()
    conversation.agent = agent
    conversation.status = ConversationStatus.HUMAN_ACTIVE
    conversation.mode = ConversationMode.HUMAN
    conversation.save(update_fields=["agent", "status", "mode", "updated_at"])

    handoff = getattr(conversation, "handoff_request", None)
    if handoff:
        wait = max(0, int((now - handoff.requested_at).total_seconds())) if handoff.requested_at else 0
        handoff.status = HandoffStatus.ACCEPTED
        handoff.accepted_by = agent
        handoff.accepted_at = now
        handoff.wait_seconds = wait
        handoff.save(update_fields=["status", "accepted_by", "accepted_at", "wait_seconds"])

    agent_name = getattr(getattr(agent, "profile", None), "full_name", None) or agent.get_full_name() or agent.email
    append_message(
        conversation=conversation,
        sender=None,
        sender_type=SenderType.SYSTEM,
        content=f"Agente asignado: {agent_name}. Ahora estás conversando directamente con un asesor.",
    )

    if conversation.client_id:
        notify_user(
            user=conversation.client,
            notification_type=NotificationType.HANDOFF_ACCEPTED,
            subject=f"{agent_name} tomó tu consulta",
            body="Tu asesor ya está conectado en el chat para ayudarte.",
            conversation_id=str(conversation.id),
        )
    payload = serialize_conversation(conversation)
    _broadcast("agent_queue", "queue.updated", payload)
    return conversation


@transaction.atomic
def close_conversation(*, conversation: Conversation, closed_by: str) -> Conversation:
    conversation.status = ConversationStatus.CLOSED
    conversation.closed_at = timezone.now()
    conversation.closed_by = closed_by
    conversation.save(update_fields=["status", "closed_at", "closed_by", "updated_at"])
    payload = serialize_conversation(conversation)
    _broadcast(f"conversation_{conversation.id}", "chat.closed", payload)
    _broadcast("agent_queue", "queue.updated", payload)
    return conversation
