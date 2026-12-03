"""Vistas REST del Asistente IA 24/7, Preferencias, Recomendaciones y Handoff (EPIC-AI)."""

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.clients.models import ClientProfile
from apps.conversations.models import ConversationStatus, SenderType
from apps.conversations.services import (
    append_message,
    get_or_create_active_conversation,
    request_handoff,
    serialize_conversation,
    serialize_message,
)
from apps.properties.models import Property
from apps.properties.permissions import IsAuthenticatedUser
from apps.properties.problems import ProblemError, ProblemResponseMixin

from .models import (
    AIAuditEvent,
    AIEventType,
    AIProvider,
    AIRecommendation,
    AISession,
    AISessionStatus,
)
from .services.ai_adapter import get_ai_service
from .services.recommendations import generate_hybrid_recommendations


def _sync_client_preferences(user, preferences: dict) -> None:
    if not user or not user.is_authenticated:
        return
    profile, _ = ClientProfile.objects.get_or_create(user=user)
    merged = dict(profile.preferences or {})
    merged.update(preferences or {})
    profile.preferences = merged
    if preferences.get("distrito"):
        profile.preferred_district = str(preferences["distrito"])[:100]
    if preferences.get("presupuesto_minimo"):
        profile.budget_min = preferences["presupuesto_minimo"]
    if preferences.get("presupuesto_maximo"):
        profile.budget_max = preferences["presupuesto_maximo"]
    if preferences.get("moneda") in ("PEN", "USD"):
        profile.budget_currency = preferences["moneda"]
    profile.save()


class AssistantChatView(ProblemResponseMixin, APIView):
    """`POST /api/v1/ai/assistant/chat` — conversación 24/7 unificada con IA."""

    permission_classes = [AllowAny]

    def post(self, request):
        message_text = str(request.data.get("message", "")).strip()
        if not message_text:
            raise ProblemError(
                code="invalid_query_parameter",
                detail="Debes enviar un mensaje para el asistente.",
                errors=[{"parameter": "message", "message": "Campo requerido."}],
            )

        guest_session_id = request.data.get("guest_session_id") or request.headers.get("X-Guest-Session")
        prop_id = request.data.get("property_id")
        prop_obj = Property.objects.filter(pk=prop_id).first() if prop_id else None

        conv = get_or_create_active_conversation(
            client=request.user if request.user.is_authenticated else None,
            guest_session_id=guest_session_id,
            property_obj=prop_obj,
        )

        # Persistir mensaje del cliente en la misma conversación continua.
        client_msg = append_message(
            conversation=conv,
            sender=request.user if request.user.is_authenticated else None,
            sender_type=SenderType.CLIENT,
            content=message_text,
        )

        # Si un agente humano ya atiende esta conversación, el bot no interrumpe (§7.2).
        if conv.status == ConversationStatus.HUMAN_ACTIVE:
            return Response(
                {
                    "conversation": serialize_conversation(conv),
                    "user_message": serialize_message(client_msg),
                    "bot_message": None,
                    "preferences": getattr(getattr(conv, "ai_session", None), "preferences", {}),
                    "recommendations": [],
                    "mode": "HUMAN",
                },
                status=status.HTTP_200_OK,
            )

        ai_service = get_ai_service()
        ai_session, _ = AISession.objects.get_or_create(
            conversation=conv,
            defaults={
                "client": request.user if request.user.is_authenticated else None,
                "provider": AIProvider.GEMINI if getattr(ai_service, "api_key", None) else AIProvider.FALLBACK,
            },
        )

        prefs = ai_service.extract_preferences(message_text, {"preferences": ai_session.preferences})
        ai_session.preferences = prefs
        ai_session.turns_count += 1
        ai_session.save(update_fields=["preferences", "turns_count"])

        if request.user.is_authenticated:
            _sync_client_preferences(request.user, prefs)

        recs, rec_usage = generate_hybrid_recommendations(
            preferences=prefs,
            ai_service=ai_service,
            ai_session=ai_session,
            user=request.user,
            limit=3,
        )

        reply_res = ai_service.generate_reply(
            {
                "message": message_text,
                "preferences": prefs,
                "recommendations": recs,
            }
        )
        if reply_res.usage.is_fallback and reply_res.usage.fallback_reason:
            ai_session.status = AISessionStatus.FALLBACK
            ai_session.fallback_reason = reply_res.usage.fallback_reason
            ai_session.save(update_fields=["status", "fallback_reason"])

        bot_msg = append_message(
            conversation=conv,
            sender=None,
            sender_type=SenderType.BOT,
            content=reply_res.reply,
            metadata={"recommendations": recs, "preferences": prefs},
        )

        AIAuditEvent.objects.create(
            ai_session=ai_session,
            user=request.user if request.user.is_authenticated else None,
            event_type=AIEventType.PREFERENCE_EXTRACTED,
            provider=reply_res.usage.provider,
            is_fallback=reply_res.usage.is_fallback or rec_usage.is_fallback,
            latency_ms=reply_res.usage.latency_ms,
            prompt_tokens=reply_res.usage.prompt_tokens,
            completion_tokens=reply_res.usage.completion_tokens,
            payload_redacted={"preferences": prefs},
        )

        conv.refresh_from_db()
        return Response(
            {
                "conversation": serialize_conversation(conv),
                "user_message": serialize_message(client_msg),
                "bot_message": serialize_message(bot_msg),
                "preferences": prefs,
                "recommendations": recs,
                "mode": "VIRTUAL",
            },
            status=status.HTTP_200_OK,
        )


class AIPreferencesView(ProblemResponseMixin, APIView):
    """`GET/PUT/PATCH /api/v1/ai/preferences` (HU-AI-02)."""

    permission_classes = [IsAuthenticatedUser]

    def get(self, request):
        profile = ClientProfile.objects.filter(user=request.user).first()
        prefs = dict(profile.preferences or {}) if profile else {}
        if profile:
            if profile.preferred_district and "distrito" not in prefs:
                prefs["distrito"] = profile.preferred_district
            if profile.budget_max and "presupuesto_maximo" not in prefs:
                prefs["presupuesto_maximo"] = float(profile.budget_max)
            if profile.budget_min and "presupuesto_minimo" not in prefs:
                prefs["presupuesto_minimo"] = float(profile.budget_min)
            prefs.setdefault("moneda", profile.budget_currency)
        return Response({"preferences": prefs}, status=status.HTTP_200_OK)

    def put(self, request):
        return self._save(request, replace=True)

    def patch(self, request):
        return self._save(request, replace=False)

    def _save(self, request, *, replace: bool):
        incoming = request.data.get("preferences", request.data)
        if not isinstance(incoming, dict):
            raise ProblemError(
                code="invalid_query_parameter",
                detail="El formato de preferencias debe ser un objeto JSON.",
            )
        profile, _ = ClientProfile.objects.get_or_create(user=request.user)
        if replace:
            profile.preferences = incoming
        else:
            merged = dict(profile.preferences or {})
            merged.update(incoming)
            profile.preferences = merged
        if incoming.get("distrito"):
            profile.preferred_district = str(incoming["distrito"])[:100]
        if incoming.get("presupuesto_minimo"):
            profile.budget_min = incoming["presupuesto_minimo"]
        if incoming.get("presupuesto_maximo"):
            profile.budget_max = incoming["presupuesto_maximo"]
        if incoming.get("moneda") in ("PEN", "USD"):
            profile.budget_currency = incoming["moneda"]
        profile.save()
        return Response({"preferences": profile.preferences}, status=status.HTTP_200_OK)


class AIRecommendationsView(ProblemResponseMixin, APIView):
    """`GET/POST /api/v1/ai/recommendations` (HU-AI-03)."""

    permission_classes = [AllowAny]

    def get(self, request):
        prefs = {}
        if request.user.is_authenticated:
            profile = ClientProfile.objects.filter(user=request.user).first()
            if profile:
                prefs = dict(profile.preferences or {})
        recs, _ = generate_hybrid_recommendations(preferences=prefs, user=request.user, limit=3)
        return Response({"results": recs, "preferences": prefs}, status=status.HTTP_200_OK)

    def post(self, request):
        prefs = request.data.get("preferences") or {}
        if not isinstance(prefs, dict):
            raise ProblemError(
                code="invalid_query_parameter",
                detail="Las preferencias deben ser un objeto JSON.",
            )
        recs, _ = generate_hybrid_recommendations(preferences=prefs, user=request.user, limit=3)
        return Response({"results": recs, "preferences": prefs}, status=status.HTTP_200_OK)


class AIHandoffView(ProblemResponseMixin, APIView):
    """`POST /api/v1/ai/handoff` — derivación a asesor humano conservando historial (HU-AI-04)."""

    permission_classes = [AllowAny]

    def post(self, request):
        conv_id = request.data.get("conversation_id")
        guest_session_id = request.data.get("guest_session_id") or request.headers.get("X-Guest-Session")
        if conv_id:
            from apps.conversations.models import Conversation

            conv = Conversation.objects.filter(pk=conv_id).first()
            if conv is None:
                raise ProblemError(
                    code="resource_not_found",
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="La conversación indicada no existe.",
                )
        else:
            conv = get_or_create_active_conversation(
                client=request.user if request.user.is_authenticated else None,
                guest_session_id=guest_session_id,
            )

        ai_session = getattr(conv, "ai_session", None)
        prefs = ai_session.preferences if ai_session else {}
        msgs = [
            {"sender_type": m.sender_type, "content": m.content}
            for m in conv.messages.order_by("created_at")
        ]
        summary = get_ai_service().summarize_for_agent(msgs, prefs)
        handoff = request_handoff(
            conversation=conv,
            requested_by=request.user if request.user.is_authenticated else None,
            summary=summary,
        )
        AIAuditEvent.objects.create(
            ai_session=ai_session,
            user=request.user if request.user.is_authenticated else None,
            event_type=AIEventType.HANDOFF,
            provider=AIProvider.LOCAL,
            payload_redacted={"handoff_id": str(handoff.id), "summary": summary},
        )
        conv.refresh_from_db()
        return Response(
            {
                "conversation": serialize_conversation(conv),
                "summary": summary,
            },
            status=status.HTTP_200_OK,
        )


class AIRecommendationClickView(ProblemResponseMixin, APIView):
    """`POST /api/v1/ai/recommendations/{id}/click` — registra clic para analítica IA."""

    permission_classes = [AllowAny]

    def post(self, request, id):
        rec = AIRecommendation.objects.filter(pk=id).first()
        if rec is None:
            raise ProblemError(
                code="resource_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Recomendación no encontrada.",
            )
        if not rec.was_clicked:
            rec.was_clicked = True
            rec.save(update_fields=["was_clicked"])
        return Response({"id": str(rec.id), "was_clicked": True}, status=status.HTTP_200_OK)
