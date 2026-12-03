import uuid

from django.conf import settings
from django.db import models


class ConversationStatus(models.TextChoices):
    BOT_ACTIVE = "BOT_ACTIVE", "Bot activo"
    WAITING_AGENT = "WAITING_AGENT", "Esperando agente"
    HUMAN_ACTIVE = "HUMAN_ACTIVE", "Atención humana"
    CLOSED = "CLOSED", "Cerrada"


class ConversationMode(models.TextChoices):
    VIRTUAL = "VIRTUAL", "Virtual (IA)"
    HUMAN = "HUMAN", "Humano"


class SenderType(models.TextChoices):
    CLIENT = "CLIENT", "Cliente"
    AGENT = "AGENT", "Agente"
    BOT = "BOT", "Asistente IA"
    SYSTEM = "SYSTEM", "Sistema"


class HandoffStatus(models.TextChoices):
    PENDING = "PENDING", "Pendiente"
    ACCEPTED = "ACCEPTED", "Aceptada"
    CANCELLED = "CANCELLED", "Cancelada"
    EXPIRED = "EXPIRED", "Expirada"


class Conversation(models.Model):
    """Hilo continuo único entre cliente, bot IA y agente humano (HU-SEC-03, HU-AI-04)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="client_conversations",
    )
    guest_session_id = models.CharField(max_length=80, null=True, blank=True, db_index=True)
    agent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="agent_conversations",
    )
    property = models.ForeignKey(
        "properties.Property",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversations",
    )
    status = models.CharField(
        max_length=20,
        choices=ConversationStatus.choices,
        default=ConversationStatus.BOT_ACTIVE,
        db_index=True,
    )
    mode = models.CharField(
        max_length=15,
        choices=ConversationMode.choices,
        default=ConversationMode.VIRTUAL,
    )
    unread_count_client = models.PositiveIntegerField(default=0)
    unread_count_agent = models.PositiveIntegerField(default=0)
    last_message_at = models.DateTimeField(null=True, blank=True, db_index=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.CharField(max_length=20, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "conversation"
        ordering = ("-last_message_at", "-created_at")

    def __str__(self):
        return f"Conv {self.id} ({self.status})"


class Message(models.Model):
    """Mensaje persistente en PostgreSQL/SQLite (HU-SEC-03, HU-SEC-06)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_messages",
    )
    sender_type = models.CharField(
        max_length=10,
        choices=SenderType.choices,
        default=SenderType.CLIENT,
    )
    content = models.TextField()
    attachments = models.JSONField(default=list, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    is_flagged = models.BooleanField(default=False, db_index=True)
    flag_reason = models.TextField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "message"
        ordering = ("created_at", "id")

    def __str__(self):
        return f"{self.sender_type}: {self.content[:40]}"


class HandoffRequest(models.Model):
    """Cola de derivación desde el Asistente IA hacia agente humano (HU-AI-04)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.OneToOneField(
        Conversation,
        on_delete=models.CASCADE,
        related_name="handoff_request",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="requested_handoffs",
    )
    assigned_agent = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_handoffs",
    )
    accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="accepted_handoffs",
    )
    status = models.CharField(
        max_length=15,
        choices=HandoffStatus.choices,
        default=HandoffStatus.PENDING,
        db_index=True,
    )
    summary = models.TextField(blank=True, default="")
    requested_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    wait_seconds = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        db_table = "handoff_request"
        ordering = ("-requested_at",)
