"""Servicios de analítica ejecutiva, reportes CSV, auditoría y supervisión IA (HU-CRM-05, HU-AI-05)."""

from __future__ import annotations

import csv
import io
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone

from apps.appointments.models import Appointment, AppointmentStatus
from apps.assistant.models import AIAuditEvent, AIRecommendation, AISession, AISessionStatus
from apps.conversations.models import (
    Conversation,
    ConversationStatus,
    HandoffRequest,
    Message,
)
from apps.conversations.presence import get_user_presence
from apps.properties.models import Property, PropertyStatus, TransactionMode
from apps.users.models import Role

from .models import AuditLog

User = get_user_model()


def build_admin_dashboard() -> dict:
    """Resumen ejecutivo real desde PostgreSQL/SQLite y Redis/presencia."""
    now = timezone.now()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    agents_qs = User.objects.select_related("profile").filter(profile__role=Role.AGENTE)
    total_agents = agents_qs.count()
    active_agents = agents_qs.filter(is_active=True).count()
    total_clients = User.objects.filter(profile__role=Role.CLIENTE).count()

    props_qs = Property.objects.all()
    total_props = props_qs.count()
    available_props = props_qs.filter(is_active=True, status=PropertyStatus.DISPONIBLE).count()
    sold_or_rented = props_qs.filter(
        status__in=[PropertyStatus.VENDIDO, PropertyStatus.ALQUILADO]
    ).count()

    appts_qs = Appointment.objects.select_related("property", "client__profile", "agent__profile")
    appts_month = appts_qs.filter(created_at__gte=month_start).count()
    appts_pending = appts_qs.filter(status=AppointmentStatus.PENDING).count()
    appts_confirmed = appts_qs.filter(status=AppointmentStatus.CONFIRMED).count()
    appts_completed = appts_qs.filter(status=AppointmentStatus.COMPLETED).count()
    appts_total = appts_qs.count()
    conversion_rate = round((appts_completed / appts_total) * 100, 1) if appts_total else 0.0

    # Citas próximas / de hoy
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start + timedelta(days=1)
    upcoming_appts = list(
        appts_qs.filter(scheduled_at__gte=today_start, scheduled_at__lt=today_end + timedelta(days=7))
        .order_by("scheduled_at")[:10]
    )
    upcoming_list = [
        {
            "id": str(a.id),
            "property_title": a.property.title,
            "client_name": getattr(getattr(a.client, "profile", None), "full_name", "") or a.client.email,
            "agent_name": getattr(getattr(a.agent, "profile", None), "full_name", "") or a.agent.email,
            "scheduled_at": a.scheduled_at.isoformat(),
            "status": a.status,
            "source": a.source,
        }
        for a in upcoming_appts
    ]

    # Rendimiento de agentes
    agent_stats = []
    for agent in agents_qs:
        profile = getattr(agent, "profile", None)
        c_total = Appointment.objects.filter(agent=agent).count()
        c_completed = Appointment.objects.filter(agent=agent, status=AppointmentStatus.COMPLETED).count()
        p_assigned = Property.objects.filter(agent=agent).count()
        agent_stats.append(
            {
                "id": str(agent.pk),
                "full_name": getattr(profile, "full_name", "") or agent.email,
                "email": agent.email,
                "is_active": agent.is_active,
                "presence": get_user_presence(agent.pk),
                "appointments_count": c_total,
                "completed_appointments": c_completed,
                "properties_count": p_assigned,
            }
        )
    agent_stats.sort(key=lambda x: x["appointments_count"], reverse=True)

    # Propiedades más visitadas
    top_properties = [
        {
            "id": str(p.id),
            "title": p.title,
            "mode": p.mode,
            "status": p.status,
            "price": float(p.price),
            "currency": p.currency,
            "appointments_count": p.appt_count,
        }
        for p in Property.objects.annotate(appt_count=Count("appointments"))
        .order_by("-appt_count", "-created_at")[:5]
    ]

    convs_waiting = Conversation.objects.filter(status=ConversationStatus.WAITING_AGENT).count()
    convs_active = Conversation.objects.filter(
        status__in=[ConversationStatus.BOT_ACTIVE, ConversationStatus.HUMAN_ACTIVE, ConversationStatus.WAITING_AGENT]
    ).count()
    flagged_messages = Message.objects.filter(is_flagged=True).count()

    return {
        "kpis": {
            "active_agents": active_agents,
            "total_agents": total_agents,
            "total_clients": total_clients,
            "appointments_month": appts_month,
            "appointments_pending": appts_pending,
            "appointments_confirmed": appts_confirmed,
            "appointments_completed": appts_completed,
            "conversion_rate": conversion_rate,
            "total_properties": total_props,
            "available_properties": available_props,
            "closed_properties": sold_or_rented,
            "active_conversations": convs_active,
            "waiting_handoffs": convs_waiting,
            "flagged_messages": flagged_messages,
        },
        "upcoming_appointments": upcoming_list,
        "agent_performance": agent_stats,
        "top_properties": top_properties,
    }


def build_admin_reports() -> dict:
    """Reportes operativos detallados (HU-CRM-05)."""
    by_status = list(
        Property.objects.values("status").annotate(count=Count("id")).order_by("status")
    )
    by_mode = list(
        Property.objects.values("mode").annotate(count=Count("id"), total_value=Sum("price")).order_by("mode")
    )
    appts_by_status = list(
        Appointment.objects.values("status").annotate(count=Count("id")).order_by("status")
    )
    appts_by_source = list(
        Appointment.objects.values("source").annotate(count=Count("id")).order_by("source")
    )
    return {
        "properties_by_status": by_status,
        "properties_by_mode": [
            {
                "mode": row["mode"],
                "count": row["count"],
                "total_value": float(row["total_value"] or 0),
            }
            for row in by_mode
        ],
        "appointments_by_status": appts_by_status,
        "appointments_by_source": appts_by_source,
        "generated_at": timezone.now().isoformat(),
    }


def export_reports_csv() -> str:
    """Genera CSV descargable con el estado de propiedades y citas."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Seccion", "Categoria", "Cantidad", "Detalle"])
    rep = build_admin_reports()
    for row in rep["properties_by_status"]:
        writer.writerow(["Propiedades por Estado", row["status"], row["count"], ""])
    for row in rep["properties_by_mode"]:
        writer.writerow(
            ["Propiedades por Modalidad", row["mode"], row["count"], f"Valor acumulado: {row['total_value']}"]
        )
    for row in rep["appointments_by_status"]:
        writer.writerow(["Citas por Estado", row["status"], row["count"], ""])
    for row in rep["appointments_by_source"]:
        writer.writerow(["Citas por Origen", row["source"], row["count"], ""])
    return buf.getvalue()


def build_ai_monitoring() -> dict:
    """Métricas y auditoría del asistente virtual IA (HU-AI-05)."""
    sessions_qs = AISession.objects.select_related("client__profile", "conversation").all()
    total_sessions = sessions_qs.count()
    fallback_sessions = sessions_qs.filter(status=AISessionStatus.FALLBACK).count()

    recs_qs = AIRecommendation.objects.all()
    total_recs = recs_qs.count()
    clicked_recs = recs_qs.filter(was_clicked=True).count()
    converted_recs = recs_qs.filter(led_to_appointment__isnull=False).count()

    events_qs = AIAuditEvent.objects.all()
    agg = events_qs.aggregate(
        avg_latency=Avg("latency_ms"),
        total_prompt_tokens=Sum("prompt_tokens"),
        total_completion_tokens=Sum("completion_tokens"),
        hallucinations=Count("id", filter=Q(was_hallucinated=True)),
        fallback_events=Count("id", filter=Q(is_fallback=True)),
    )

    handoffs_qs = HandoffRequest.objects.all()
    total_handoffs = handoffs_qs.count()
    avg_wait = handoffs_qs.aggregate(avg=Avg("wait_seconds"))["avg"]

    recent_sessions = [
        {
            "id": str(s.id),
            "conversation_id": str(s.conversation_id),
            "client_name": (
                getattr(getattr(s.client, "profile", None), "full_name", None)
                or (s.client.email if s.client else "Visitante anónimo")
            ),
            "provider": s.provider,
            "model_name": s.model_name,
            "status": s.status,
            "turns_count": s.turns_count,
            "preferences": s.preferences,
            "fallback_reason": s.fallback_reason,
            "started_at": s.started_at.isoformat(),
        }
        for s in sessions_qs[:25]
    ]

    return {
        "metrics": {
            "total_sessions": total_sessions,
            "fallback_sessions": fallback_sessions,
            "total_recommendations": total_recs,
            "clicked_recommendations": clicked_recs,
            "click_through_rate": round((clicked_recs / total_recs) * 100, 1) if total_recs else 0.0,
            "appointment_conversions": converted_recs,
            "avg_latency_ms": round(float(agg["avg_latency"] or 0), 1),
            "total_prompt_tokens": int(agg["total_prompt_tokens"] or 0),
            "total_completion_tokens": int(agg["total_completion_tokens"] or 0),
            "hallucination_count": int(agg["hallucinations"] or 0),
            "fallback_event_count": int(agg["fallback_events"] or 0),
            "total_handoffs": total_handoffs,
            "avg_handoff_wait_seconds": round(float(avg_wait or 0), 1),
        },
        "recent_sessions": recent_sessions,
    }


def list_audit_logs(limit: int = 100) -> list[dict]:
    logs = AuditLog.objects.select_related("user__profile").all()[:limit]
    return [
        {
            "id": entry.id,
            "actor": (
                getattr(getattr(entry.user, "profile", None), "full_name", None)
                or (entry.user.email if entry.user else "Sistema")
            ),
            "actor_role": entry.actor_role,
            "action": entry.action,
            "entity_type": entry.entity_type,
            "entity_id": entry.entity_id,
            "before_snapshot": entry.before_snapshot,
            "after_snapshot": entry.after_snapshot,
            "created_at": entry.created_at.isoformat(),
        }
        for entry in logs
    ]
