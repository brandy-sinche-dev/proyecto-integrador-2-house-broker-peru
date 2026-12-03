"""Vistas REST de conversaciones, derivación humana, presencia y auditoría (HU-SEC-03/04/06, HU-AI-04)."""

from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import AuditLog
from apps.properties.models import Property
from apps.properties.permissions import (
    ROLE_ADMIN,
    ROLE_AGENT,
    ROLE_CLIENT,
    IsAdminUser,
    IsAgentOrAdminRole,
    IsAuthenticatedUser,
    _role_of,
)
from apps.properties.problems import ProblemError, ProblemResponseMixin

from .models import Conversation, ConversationStatus, Message, SenderType
from .presence import (
    PRESENCE_ONLINE,
    VALID_PRESENCE,
    get_agents_presence,
    set_user_presence,
)
from .services import (
    accept_conversation,
    append_message,
    can_access_conversation,
    cancel_handoff,
    close_conversation,
    get_or_create_active_conversation,
    mark_messages_read,
    request_handoff,
    serialize_conversation,
    serialize_message,
)


def _resolve_conversation(request, conv_id: str) -> Conversation:
    conv = (
        Conversation.objects.select_related(
            "client__profile", "agent__profile", "property", "handoff_request"
        )
        .filter(pk=conv_id)
        .first()
    )
    if conv is None:
        raise ProblemError(
            code="resource_not_found",
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La conversación solicitada no existe.",
        )
    guest_id = request.headers.get("X-Guest-Session") or request.query_params.get("guest_session_id")
    if not can_access_conversation(request.user, conv, guest_session_id=guest_id):
        raise ProblemError(
            code="forbidden",
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para acceder a esta conversación.",
        )
    return conv


class ConversationListCreateView(ProblemResponseMixin, APIView):
    """`GET/POST /api/v1/conversations`."""

    permission_classes = [IsAuthenticatedUser]

    def get(self, request):
        role = _role_of(request.user)
        qs = Conversation.objects.select_related(
            "client__profile", "agent__profile", "property", "handoff_request"
        )
        status_filter = request.query_params.get("status")
        if role == ROLE_ADMIN:
            pass
        elif role == ROLE_AGENT:
            qs = qs.filter(Q(agent=request.user) | Q(status=ConversationStatus.WAITING_AGENT))
        else:
            qs = qs.filter(client=request.user)

        if status_filter:
            qs = qs.filter(status=status_filter)

        items = [serialize_conversation(c) for c in qs[:50]]
        return Response({"results": items, "count": len(items)}, status=status.HTTP_200_OK)

    def post(self, request):
        prop_id = request.data.get("property_id")
        prop_obj = Property.objects.filter(pk=prop_id).first() if prop_id else None
        conv = get_or_create_active_conversation(
            client=request.user,
            property_obj=prop_obj,
        )
        return Response(serialize_conversation(conv), status=status.HTTP_201_CREATED)


class ConversationDetailView(ProblemResponseMixin, APIView):
    """`GET /api/v1/conversations/{id}`."""

    permission_classes = [AllowAny]

    def get(self, request, id):
        if not (request.user and request.user.is_authenticated) and not (
            request.headers.get("X-Guest-Session") or request.query_params.get("guest_session_id")
        ):
            raise ProblemError(
                code="unauthorized",
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Falta el encabezado 'Authorization' o la sesión no es válida.",
            )
        conv = _resolve_conversation(request, id)
        data = serialize_conversation(conv)
        data["messages"] = [serialize_message(m) for m in conv.messages.select_related("sender__profile").all()]
        return Response(data, status=status.HTTP_200_OK)


class ConversationMessagesView(ProblemResponseMixin, APIView):
    """`GET/POST /api/v1/conversations/{id}/messages`."""

    permission_classes = [IsAuthenticatedUser]

    def get(self, request, id):
        conv = _resolve_conversation(request, id)
        msgs = [serialize_message(m) for m in conv.messages.select_related("sender__profile").all()]
        return Response({"results": msgs, "count": len(msgs)}, status=status.HTTP_200_OK)

    def post(self, request, id):
        conv = _resolve_conversation(request, id)
        if conv.status == ConversationStatus.CLOSED:
            raise ProblemError(
                code="invalid_conversation_state",
                status_code=status.HTTP_409_CONFLICT,
                detail="La conversación está cerrada.",
            )
        content = str(request.data.get("content", "")).strip()
        if not content:
            raise ProblemError(
                code="invalid_query_parameter",
                detail="El mensaje no puede estar vacío.",
                errors=[{"parameter": "content", "message": "Campo requerido."}],
            )
        role = _role_of(request.user)
        sender_type = SenderType.AGENT if role in (ROLE_AGENT, ROLE_ADMIN) else SenderType.CLIENT
        msg = append_message(
            conversation=conv,
            sender=request.user,
            sender_type=sender_type,
            content=content,
            attachments=request.data.get("attachments") or [],
        )
        return Response(serialize_message(msg), status=status.HTTP_201_CREATED)


class ConversationReadView(ProblemResponseMixin, APIView):
    """`POST /api/v1/conversations/{id}/read`."""

    permission_classes = [IsAuthenticatedUser]

    def post(self, request, id):
        conv = _resolve_conversation(request, id)
        role = _role_of(request.user) or ROLE_CLIENT
        updated = mark_messages_read(conv, role)
        return Response({"marked_read": updated}, status=status.HTTP_200_OK)


class ConversationHandoffView(ProblemResponseMixin, APIView):
    """`POST /api/v1/conversations/{id}/handoff`."""

    permission_classes = [IsAuthenticatedUser]

    def post(self, request, id):
        conv = _resolve_conversation(request, id)
        summary = str(request.data.get("summary", "")).strip()
        request_handoff(conversation=conv, requested_by=request.user, summary=summary)
        conv.refresh_from_db()
        return Response(serialize_conversation(conv), status=status.HTTP_200_OK)


class ConversationHandoffCancelView(ProblemResponseMixin, APIView):
    """`POST /api/v1/conversations/{id}/handoff/cancel`."""

    permission_classes = [IsAuthenticatedUser]

    def post(self, request, id):
        conv = _resolve_conversation(request, id)
        cancel_handoff(conv)
        conv.refresh_from_db()
        return Response(serialize_conversation(conv), status=status.HTTP_200_OK)


class AgentConversationAcceptView(ProblemResponseMixin, APIView):
    """`POST /api/v1/agent/conversations/{id}/accept`."""

    permission_classes = [IsAgentOrAdminRole]

    def post(self, request, id):
        conv = _resolve_conversation(request, id)
        accept_conversation(conversation=conv, agent=request.user)
        conv.refresh_from_db()
        return Response(serialize_conversation(conv), status=status.HTTP_200_OK)


class AgentConversationCloseView(ProblemResponseMixin, APIView):
    """`POST /api/v1/agent/conversations/{id}/close`."""

    permission_classes = [IsAgentOrAdminRole]

    def post(self, request, id):
        conv = _resolve_conversation(request, id)
        role = _role_of(request.user) or ROLE_AGENT
        close_conversation(conversation=conv, closed_by=role)
        conv.refresh_from_db()
        return Response(serialize_conversation(conv), status=status.HTTP_200_OK)


class PresenceHeartbeatView(ProblemResponseMixin, APIView):
    """`POST /api/v1/presence/heartbeat` (HU-SEC-04)."""

    permission_classes = [IsAuthenticatedUser]

    def post(self, request):
        requested_status = str(request.data.get("status", PRESENCE_ONLINE)).upper()
        if requested_status not in VALID_PRESENCE:
            raise ProblemError(
                code="invalid_query_parameter",
                detail="Estado de presencia inválido.",
                errors=[{"parameter": "status", "message": "Use CONECTADO, AUSENTE o DESCONECTADO."}],
            )
        current = set_user_presence(request.user.pk, requested_status)
        return Response({"user_id": str(request.user.pk), "presence": current}, status=status.HTTP_200_OK)


class AdminAgentsPresenceView(ProblemResponseMixin, APIView):
    """`GET /api/v1/admin/agents/presence` (HU-SEC-04)."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response({"results": get_agents_presence()}, status=status.HTTP_200_OK)


class AdminConversationsAuditView(ProblemResponseMixin, APIView):
    """`GET /api/v1/admin/conversations` — supervisión de chats (HU-SEC-06)."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        qs = Conversation.objects.select_related(
            "client__profile", "agent__profile", "property", "handoff_request"
        )
        status_filter = request.query_params.get("status")
        unanswered = request.query_params.get("unanswered") == "true"
        flagged = request.query_params.get("flagged") == "true"
        if status_filter:
            qs = qs.filter(status=status_filter)
        if unanswered:
            qs = qs.filter(unread_count_agent__gt=0)
        if flagged:
            qs = qs.filter(messages__is_flagged=True).distinct()
        results = [serialize_conversation(c) for c in qs[:100]]
        return Response({"results": results, "count": len(results)}, status=status.HTTP_200_OK)


class AdminFlagMessageView(ProblemResponseMixin, APIView):
    """`PATCH /api/v1/admin/conversations/messages/{message_id}/flag` (HU-SEC-06)."""

    permission_classes = [IsAdminUser]

    def patch(self, request, message_id):
        msg = Message.objects.filter(pk=message_id).first()
        if msg is None:
            raise ProblemError(
                code="resource_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
                detail="El mensaje solicitado no existe.",
            )
        before = {"is_flagged": msg.is_flagged, "flag_reason": msg.flag_reason}
        msg.is_flagged = bool(request.data.get("is_flagged", True))
        msg.flag_reason = request.data.get("flag_reason") or None
        msg.save(update_fields=["is_flagged", "flag_reason"])
        AuditLog.objects.create(
            user=request.user,
            actor_role=_role_of(request.user) or ROLE_ADMIN,
            action="MESSAGE_FLAG_UPDATED",
            entity_type="Message",
            entity_id=str(msg.id),
            before_snapshot=before,
            after_snapshot={"is_flagged": msg.is_flagged, "flag_reason": msg.flag_reason},
        )
        return Response(serialize_message(msg), status=status.HTTP_200_OK)
