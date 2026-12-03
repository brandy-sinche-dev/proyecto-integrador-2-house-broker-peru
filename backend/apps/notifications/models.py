import uuid

from django.conf import settings
from django.db import models


class NotificationType(models.TextChoices):
    APPOINTMENT_CONFIRMED = "APPOINTMENT_CONFIRMED", "Cita confirmada"
    APPOINTMENT_RESCHEDULED = "APPOINTMENT_RESCHEDULED", "Cita reprogramada"
    APPOINTMENT_CANCELLED = "APPOINTMENT_CANCELLED", "Cita cancelada"
    APPOINTMENT_CREATED = "APPOINTMENT_CREATED", "Nueva cita registrada"
    APPOINTMENT_REMINDER = "APPOINTMENT_REMINDER", "Recordatorio de cita"
    NEW_MESSAGE = "NEW_MESSAGE", "Nuevo mensaje"
    HANDOFF_REQUESTED = "HANDOFF_REQUESTED", "Solicitud de atención humana"
    HANDOFF_ACCEPTED = "HANDOFF_ACCEPTED", "Agente asignado a conversación"
    NEW_LEAD = "NEW_LEAD", "Nuevo lead asignado"
    NEW_PROPERTY_ASSIGNED = "NEW_PROPERTY_ASSIGNED", "Nueva propiedad asignada"
    PASSWORD_CHANGED = "PASSWORD_CHANGED", "Contraseña actualizada"


class NotificationChannel(models.TextChoices):
    IN_APP = "IN_APP", "En plataforma"
    EMAIL = "EMAIL", "Correo electrónico"
    PUSH = "PUSH", "Push"


class Notification(models.Model):
    """Notificación persistente omnicanal (HU-SEC-05, RF-SEC-05)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    type = models.CharField(
        max_length=40,
        choices=NotificationType.choices,
        default=NotificationType.NEW_MESSAGE,
    )
    channel = models.CharField(
        max_length=15,
        choices=NotificationChannel.choices,
        default=NotificationChannel.IN_APP,
    )
    subject = models.CharField(max_length=200)
    body = models.TextField()
    context = models.JSONField(default=dict, blank=True)
    appointment_id = models.CharField(max_length=64, blank=True, null=True)
    conversation_id = models.CharField(max_length=64, blank=True, null=True)
    property_id = models.CharField(max_length=64, blank=True, null=True)
    sent_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "notification"
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.type} -> {self.user_id}"
