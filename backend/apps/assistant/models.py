import uuid

from django.conf import settings
from django.db import models


class AIProvider(models.TextChoices):
    GEMINI = "GEMINI", "Google Gemini"
    LOCAL = "LOCAL", "Motor Local"
    FALLBACK = "FALLBACK", "Fallback Reglas"


class AISessionStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Activa"
    COMPLETED = "COMPLETED", "Completada"
    FALLBACK = "FALLBACK", "Modo respaldo"
    ABORTED = "ABORTED", "Abortada"


class AIEventType(models.TextChoices):
    PREFERENCE_EXTRACTED = "PREFERENCE_EXTRACTED", "Preferencias extraídas"
    SCORED = "SCORED", "Recomendación puntuada"
    HANDOFF = "HANDOFF", "Derivación a humano"
    ERROR = "ERROR", "Error / Fallback IA"


class AISession(models.Model):
    """Sesión del asistente virtual asociada a una conversación (HU-AI-01)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.OneToOneField(
        "conversations.Conversation",
        on_delete=models.CASCADE,
        related_name="ai_session",
    )
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_sessions",
    )
    provider = models.CharField(
        max_length=15,
        choices=AIProvider.choices,
        default=AIProvider.GEMINI,
    )
    model_name = models.CharField(max_length=80, default="gemini-3.1-flash-lite")
    preferences = models.JSONField(default=dict, blank=True)
    turns_count = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=15,
        choices=AISessionStatus.choices,
        default=AISessionStatus.ACTIVE,
    )
    fallback_reason = models.CharField(max_length=255, null=True, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "ai_session"
        ordering = ("-started_at",)


class AIRecommendation(models.Model):
    """Recomendación generada por el motor híbrido (HU-AI-02, HU-AI-03)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ai_session = models.ForeignKey(
        AISession,
        on_delete=models.CASCADE,
        related_name="recommendations",
    )
    property = models.ForeignKey(
        "properties.Property",
        on_delete=models.CASCADE,
        related_name="ai_recommendations",
    )
    position = models.PositiveSmallIntegerField(default=1)
    rules_score = models.FloatField(default=0.0)
    llm_score = models.FloatField(null=True, blank=True)
    final_score = models.FloatField(default=0.0)
    reasons = models.JSONField(default=list, blank=True)
    explanation = models.TextField(blank=True, default="")
    was_clicked = models.BooleanField(default=False)
    led_to_appointment = models.ForeignKey(
        "appointments.Appointment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="originating_recommendations",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "ai_recommendation"
        ordering = ("position", "-created_at")


class AIAuditEvent(models.Model):
    """Telemetría y auditoría de respuestas del asistente IA (HU-AI-05)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ai_session = models.ForeignKey(
        AISession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_audit_events",
    )
    event_type = models.CharField(
        max_length=30,
        choices=AIEventType.choices,
        default=AIEventType.SCORED,
    )
    provider = models.CharField(max_length=20, default=AIProvider.GEMINI)
    is_fallback = models.BooleanField(default=False)
    was_hallucinated = models.BooleanField(default=False)
    latency_ms = models.PositiveIntegerField(default=0)
    prompt_tokens = models.PositiveIntegerField(default=0)
    completion_tokens = models.PositiveIntegerField(default=0)
    payload_redacted = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "ai_audit_event"
        ordering = ("-created_at",)
