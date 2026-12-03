"""Pruebas de integración y unidad para IA, Conversaciones, WebSockets, Presencia, Notificaciones, Auditoría y Admin."""

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from channels.testing.websocket import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.core import mail
from rest_framework.test import APIClient

from apps.assistant.models import AIAuditEvent, AIRecommendation, AISession
from apps.assistant.services.ai_adapter import GeminiAdapter
from apps.assistant.services.recommendations import compute_rules_score, generate_hybrid_recommendations
from apps.conversations.models import Conversation, ConversationStatus, Message, SenderType
from apps.conversations.presence import (
    PRESENCE_AWAY,
    PRESENCE_OFFLINE,
    PRESENCE_ONLINE,
    get_user_presence,
    set_user_presence,
)
from apps.notifications.models import Notification
from apps.properties.models import District, Property, PropertyStatus, PropertyType, TransactionMode
from apps.users.models import Role, UserProfile
from config.asgi import application

User = get_user_model()


@pytest.fixture
def accounts(db):
    admin = User.objects.create_user(
        username="admin@hb.pe", email="admin@hb.pe", password="HouseBroker2026!", is_staff=True, is_superuser=True
    )
    UserProfile.objects.create(user=admin, full_name="Admin HB", role=Role.ADMINISTRADOR)

    agent = User.objects.create_user(username="agent@hb.pe", email="agent@hb.pe", password="HouseBroker2026!")
    UserProfile.objects.create(user=agent, full_name="Agente Uno", role=Role.AGENTE)

    client = User.objects.create_user(username="client@hb.pe", email="client@hb.pe", password="HouseBroker2026!")
    UserProfile.objects.create(user=client, full_name="Cliente Uno", role=Role.CLIENTE)

    district = District.objects.create(ubigeo="150122", name="Miraflores", province="Lima")
    prop = Property.objects.create(
        code="HB-T001",
        title="Departamento moderno en Miraflores",
        description="Con piscina, cochera y seguridad 24/7",
        price=180000,
        currency="PEN",
        mode=TransactionMode.VENTA,
        property_type=PropertyType.DEPARTAMENTO,
        status=PropertyStatus.DISPONIBLE,
        district=district,
        address="Av. Larco 100",
        bedrooms=3,
        bathrooms=2,
        parking_spaces=1,
        accepts_pets=True,
        agent=agent,
        created_by=agent,
        is_active=True,
    )
    prop_usd = Property.objects.create(
        code="HB-T002",
        title="Casa de alquiler en San Isidro",
        description="Jardín y terraza",
        price=1500,
        currency="USD",
        mode=TransactionMode.ALQUILER,
        property_type=PropertyType.CASA,
        status=PropertyStatus.DISPONIBLE,
        district=district,
        address="Av. Prado 200",
        bedrooms=4,
        bathrooms=3,
        parking_spaces=2,
        accepts_pets=False,
        agent=agent,
        created_by=agent,
        is_active=True,
    )
    return {"admin": admin, "agent": agent, "client": client, "prop": prop, "prop_usd": prop_usd, "district": district}


@pytest.mark.django_db
def test_auth_me_logout_ws_ticket_and_password_reset_email(accounts):
    api = APIClient()
    login_res = api.post("/api/v1/auth/login", {"email": "client@hb.pe", "password": "HouseBroker2026!"}, format="json")
    assert login_res.status_code == 200
    token = login_res.data["access"]
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    me_res = api.get("/api/v1/auth/me")
    assert me_res.status_code == 200
    assert me_res.data["email"] == "client@hb.pe"

    patch_res = api.patch("/api/v1/auth/me", {"full_name": "Cliente Actualizado", "phone": "999888777"}, format="json")
    assert patch_res.status_code == 200
    assert patch_res.data["full_name"] == "Cliente Actualizado"
    assert patch_res.data["phone"] == "999888777"

    # Error de validación de nombre corto
    bad_me = api.patch("/api/v1/auth/me", {"full_name": "A"}, format="json")
    assert bad_me.status_code == 400

    ticket_res = api.post("/api/v1/auth/ws-ticket")
    assert ticket_res.status_code == 200
    assert "ticket" in ticket_res.data

    reset_res = api.post("/api/v1/auth/password-reset/", {"email": "client@hb.pe"}, format="json")
    assert reset_res.status_code == 202
    assert len(mail.outbox) >= 1

    logout_res = api.post("/api/v1/auth/logout")
    assert logout_res.status_code == 200


@pytest.mark.django_db
def test_ai_chat_preferences_recommendations_and_handoff_lifecycle(accounts):
    api = APIClient()
    api.force_authenticate(user=accounts["client"])

    # Validación mensaje vacío
    assert api.post("/api/v1/ai/assistant/chat", {"message": ""}, format="json").status_code == 400

    chat_res = api.post(
        "/api/v1/ai/assistant/chat",
        {"message": "Busco comprar departamento en Miraflores hasta 200000 soles con 3 dormitorios, 2 banos, piscina, cochera y mascotas"},
        format="json",
    )
    assert chat_res.status_code == 200
    data = chat_res.data
    assert data["mode"] == "VIRTUAL"
    assert data["preferences"]["distrito"] == "Miraflores"
    assert data["preferences"]["operacion"] == "VENTA"
    assert len(data["recommendations"]) >= 1
    assert data["recommendations"][0]["id"] == str(accounts["prop"].id)
    conv_id = data["conversation"]["id"]
    rec_id = data["recommendations"][0]["recommendation_id"]

    # Clic en recomendación
    click_res = api.post(f"/api/v1/ai/recommendations/{rec_id}/click")
    assert click_res.status_code == 200
    assert AIRecommendation.objects.get(pk=rec_id).was_clicked is True
    assert api.post("/api/v1/ai/recommendations/00000000-0000-0000-0000-000000000000/click").status_code == 404

    # Preferencias persistidas (GET, PUT, PATCH)
    pref_res = api.get("/api/v1/ai/preferences")
    assert pref_res.status_code == 200
    assert pref_res.data["preferences"]["distrito"] == "Miraflores"

    pref_patch = api.patch("/api/v1/ai/preferences", {"acepta_mascotas": True, "presupuesto_minimo": 50000}, format="json")
    assert pref_patch.status_code == 200
    assert pref_patch.data["preferences"]["acepta_mascotas"] is True

    pref_put = api.put("/api/v1/ai/preferences", {"distrito": "Miraflores", "moneda": "USD", "presupuesto_maximo": 100000}, format="json")
    assert pref_put.status_code == 200

    rec_res = api.get("/api/v1/ai/recommendations")
    assert rec_res.status_code == 200
    assert len(rec_res.data["results"]) >= 1

    rec_post = api.post("/api/v1/ai/recommendations", {"preferences": {"operacion": "ALQUILER", "moneda": "USD", "presupuesto_maximo": 2000}}, format="json")
    assert rec_post.status_code == 200

    # Derivación y cancelación
    handoff_res = api.post("/api/v1/ai/handoff", {"conversation_id": conv_id}, format="json")
    assert handoff_res.status_code == 200
    assert handoff_res.data["conversation"]["status"] == ConversationStatus.WAITING_AGENT

    cancel_res = api.post(f"/api/v1/conversations/{conv_id}/handoff/cancel")
    assert cancel_res.status_code == 200
    assert cancel_res.data["status"] == ConversationStatus.BOT_ACTIVE

    # Volver a derivar vía endpoint /conversations/{id}/handoff
    assert api.post(f"/api/v1/conversations/{conv_id}/handoff", {"summary": "Necesito tour"}, format="json").status_code == 200

    # Agente lista, acepta y responde
    agent_api = APIClient()
    agent_api.force_authenticate(user=accounts["agent"])
    list_convs = agent_api.get("/api/v1/conversations?status=WAITING_AGENT")
    assert list_convs.status_code == 200
    assert len(list_convs.data["results"]) >= 1

    accept_res = agent_api.post(f"/api/v1/agent/conversations/{conv_id}/accept")
    assert accept_res.status_code == 200
    assert accept_res.data["status"] == ConversationStatus.HUMAN_ACTIVE

    # Mientras un agente atiende, el bot no interrumpe si el cliente escribe en /ai/assistant/chat
    human_turn = api.post("/api/v1/ai/assistant/chat", {"message": "Gracias, quedo atento"}, format="json")
    assert human_turn.status_code == 200
    assert human_turn.data["mode"] == "HUMAN"

    msg_res = agent_api.post(
        f"/api/v1/conversations/{conv_id}/messages",
        {"content": "Hola, soy tu asesor humano. ¿Cuándo deseas visitar?"},
        format="json",
    )
    assert msg_res.status_code == 201
    assert msg_res.data["sender_type"] == SenderType.AGENT
    assert api.get(f"/api/v1/conversations/{conv_id}/messages").status_code == 200
    assert api.get(f"/api/v1/conversations/{conv_id}").status_code == 200

    read_res = api.post(f"/api/v1/conversations/{conv_id}/read")
    assert read_res.status_code == 200

    # Cliente tiene notificación de handoff/mensaje
    notif_res = api.get("/api/v1/notifications")
    assert notif_res.status_code == 200
    assert notif_res.data["unread_count"] >= 1
    first_notif_id = notif_res.data["results"][0]["id"]
    assert api.get("/api/v1/notifications?unread=true").status_code == 200
    assert api.patch(f"/api/v1/notifications/{first_notif_id}/read").status_code == 200
    assert api.post("/api/v1/notifications/read-all").status_code == 200

    # Cierre de conversación
    close_res = agent_api.post(f"/api/v1/agent/conversations/{conv_id}/close")
    assert close_res.status_code == 200
    assert close_res.data["status"] == ConversationStatus.CLOSED
    # No se puede enviar mensaje en conversación cerrada
    assert agent_api.post(f"/api/v1/conversations/{conv_id}/messages", {"content": "x"}, format="json").status_code == 409


@pytest.mark.django_db
def test_hybrid_recommendation_discards_hallucinated_property_ids(accounts):
    conv = Conversation.objects.create(client=accounts["client"])
    session = AISession.objects.create(conversation=conv, client=accounts["client"])

    class HallucinatingAI:
        def extract_preferences(self, message, context):
            return {}

        def score_candidates(self, preferences, properties):
            from apps.assistant.services.ai_adapter import AIUsageStats

            return [
                {"property_id": "00000000-0000-0000-0000-000000000000", "llm_score": 99, "explanation": "Falsa"},
                {"property_id": str(accounts["prop"].id), "llm_score": 90, "explanation": "Real"},
            ], AIUsageStats(provider="GEMINI", is_fallback=False, latency_ms=120, prompt_tokens=50, completion_tokens=20)

        def generate_reply(self, context):
            pass

        def summarize_for_agent(self, conversation, preferences=None):
            return ""

    recs, _ = generate_hybrid_recommendations(
        preferences={"distrito": "Miraflores"},
        ai_service=HallucinatingAI(),
        ai_session=session,
        user=accounts["client"],
    )
    assert all(r["id"] != "00000000-0000-0000-0000-000000000000" for r in recs)
    assert recs[0]["id"] == str(accounts["prop"].id)
    assert AIAuditEvent.objects.filter(ai_session=session, was_hallucinated=True).exists()


@pytest.mark.django_db
def test_gemini_adapter_success_and_fallback(accounts):
    adapter = GeminiAdapter(api_key="fake-key", model_name="gemini-3.1-flash-lite")

    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = [
        SimpleNamespace(text='{"distrito": "San Isidro", "operacion": "ALQUILER"}'),
        SimpleNamespace(
            text=f'[{{"property_id": "{accounts["prop_usd"].id}", "llm_score": 92, "explanation": "Ideal"}}]',
            usage_metadata=SimpleNamespace(prompt_token_count=40, candidates_token_count=20),
        ),
        SimpleNamespace(
            text="Te recomiendo esta casa en San Isidro.",
            usage_metadata=SimpleNamespace(prompt_token_count=60, candidates_token_count=15),
        ),
    ]
    with patch.object(adapter, "_client", return_value=mock_client):
        prefs = adapter.extract_preferences("Busco alquiler de casa en San Isidro por $1.5k", {})
        assert prefs["distrito"] == "San Isidro"
        assert prefs["operacion"] == "ALQUILER"
        scores, usage = adapter.score_candidates(prefs, [{"id": str(accounts["prop_usd"].id), "title": "Casa", "price": 1500, "currency": "USD", "mode": "ALQUILER", "property_type": "CASA"}])
        assert usage.provider == "GEMINI"
        assert scores[0]["llm_score"] == 92
        reply = adapter.generate_reply({"message": "hola", "preferences": prefs, "recommendations": [{"title": "Casa", "district": "San Isidro", "price": 1500, "currency": "USD", "match_score": 90}]})
        assert "San Isidro" in reply.reply
        summary = adapter.summarize_for_agent([{"sender_type": "CLIENT", "content": "Quiero visitar"}], prefs)
        assert "Resumen IA" in summary

    # Fallback ante 429 / excepción
    with patch.object(adapter, "_client", side_effect=RuntimeError("429 Quota exceeded")):
        prefs = adapter.extract_preferences("Busco oficina en Surco hasta 300 mil soles", {})
        assert prefs["distrito"] == "Santiago de Surco"
        assert prefs["tipo_propiedad"] == "OFICINA"
        _, fb_usage = adapter.score_candidates(prefs, [{"id": str(accounts["prop"].id), "rules_score": 70}])
        assert fb_usage.is_fallback is True
        reply = adapter.generate_reply({"message": "hola", "preferences": prefs, "recommendations": []})
        assert reply.usage.is_fallback is True
        assert "429" in (reply.usage.fallback_reason or "")


@pytest.mark.django_db
def test_presence_admin_dashboard_reports_audit_users_and_clients_crm(accounts):
    api = APIClient()
    api.force_authenticate(user=accounts["agent"])
    assert api.post("/api/v1/presence/heartbeat", {"status": PRESENCE_ONLINE}, format="json").status_code == 200
    assert get_user_presence(accounts["agent"].pk) == PRESENCE_ONLINE
    assert api.post("/api/v1/presence/heartbeat", {"status": PRESENCE_AWAY}, format="json").status_code == 200
    assert get_user_presence(accounts["agent"].pk) == PRESENCE_AWAY
    assert set_user_presence(accounts["agent"].pk, PRESENCE_OFFLINE) == PRESENCE_OFFLINE
    assert get_user_presence(accounts["agent"].pk) == PRESENCE_OFFLINE
    assert api.post("/api/v1/presence/heartbeat", {"status": "INVALIDO"}, format="json").status_code == 400

    admin_api = APIClient()
    admin_api.force_authenticate(user=accounts["admin"])

    create_user_res = admin_api.post(
        "/api/v1/admin/users",
        {
            "email": "nuevo.agente@hb.pe",
            "full_name": "Nuevo Agente",
            "password": "HouseBroker2026!",
            "role": "AGENTE",
        },
        format="json",
    )
    assert create_user_res.status_code == 201
    new_uid = create_user_res.data["id"]

    assert admin_api.patch(f"/api/v1/admin/users/{new_uid}/status", {"is_active": False}, format="json").status_code == 200
    assert admin_api.get("/api/v1/admin/users?role=AGENTE&is_active=false&search=Nuevo").status_code == 200
    assert admin_api.get("/api/v1/admin/agents/presence").status_code == 200
    assert admin_api.get("/api/v1/agents").status_code == 200

    dash_res = admin_api.get("/api/v1/admin/dashboard")
    assert dash_res.status_code == 200
    assert dash_res.data["kpis"]["total_properties"] >= 2

    rep_res = admin_api.get("/api/v1/admin/reports")
    assert rep_res.status_code == 200
    csv_res = admin_api.get("/api/v1/admin/reports/export")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res["Content-Type"]

    conv = Conversation.objects.create(client=accounts["client"], agent=accounts["agent"])
    msg = Message.objects.create(conversation=conv, sender=accounts["client"], sender_type=SenderType.CLIENT, content="Test")
    flag_res = admin_api.patch(
        f"/api/v1/admin/conversations/messages/{msg.id}/flag",
        {"is_flagged": True, "flag_reason": "Revisión de calidad"},
        format="json",
    )
    assert flag_res.status_code == 200
    assert flag_res.data["is_flagged"] is True

    assert admin_api.get("/api/v1/admin/conversations?flagged=true").status_code == 200
    assert admin_api.get("/api/v1/admin/ai-monitoring").status_code == 200
    audit_res = admin_api.get("/api/v1/admin/audit")
    assert audit_res.status_code == 200
    assert len(audit_res.data["results"]) >= 2

    cli_dir = admin_api.get("/api/v1/clients")
    assert cli_dir.status_code == 200
    assert len(cli_dir.data["results"]) >= 1

    patch_profile = admin_api.patch(
        f"/api/v1/clients/{accounts['client'].id}/profile",
        {"lead_stage": "CONTACTADO", "interest_level": 4, "preferred_district": "Miraflores"},
        format="json",
    )
    assert patch_profile.status_code == 200
    assert patch_profile.data["preferences"]["lead_stage"] == "CONTACTADO"


@pytest.mark.django_db(transaction=True)
def test_websocket_consumers_and_ticket_auth(accounts):
    api = APIClient()
    login_res = api.post("/api/v1/auth/login", {"email": "client@hb.pe", "password": "HouseBroker2026!"}, format="json")
    client_token = login_res.data["access"]
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {client_token}")
    ticket = api.post("/api/v1/auth/ws-ticket").data["ticket"]

    agent_login = APIClient().post("/api/v1/auth/login", {"email": "agent@hb.pe", "password": "HouseBroker2026!"}, format="json")
    agent_token = agent_login.data["access"]

    conv = Conversation.objects.create(client=accounts["client"], agent=accounts["agent"], status=ConversationStatus.HUMAN_ACTIVE)

    async def run_ws():
        # Conexión sin credenciales -> 4401
        unauth = WebsocketCommunicator(application, f"/ws/conversations/{conv.id}/")
        connected, code = await unauth.connect()
        assert not connected

        # Conexión cliente con ticket efímero
        c_comm = WebsocketCommunicator(application, f"/ws/conversations/{conv.id}/?ticket={ticket}")
        connected, _ = await c_comm.connect()
        assert connected

        # Conexión agente con JWT y cola de agentes + notificaciones
        a_comm = WebsocketCommunicator(application, f"/ws/conversations/{conv.id}/?token={agent_token}")
        assert (await a_comm.connect())[0]

        q_comm = WebsocketCommunicator(application, f"/ws/agent/queue/?token={agent_token}")
        assert (await q_comm.connect())[0]

        n_comm = WebsocketCommunicator(application, f"/ws/notifications/?token={client_token}")
        assert (await n_comm.connect())[0]

        await c_comm.send_json_to({"type": "typing", "is_typing": True})
        ev_typing = await a_comm.receive_json_from()
        assert ev_typing["type"] == "typing"

        await c_comm.send_json_to({"type": "message.send", "content": "Hola por WS!"})
        ev_msg = await a_comm.receive_json_from()
        assert ev_msg["type"] == "message"
        assert ev_msg["data"]["content"] == "Hola por WS!"

        await a_comm.send_json_to({"type": "message.read"})
        # `c_comm` también recibió sus propios eventos typing y message del grupo
        assert (await c_comm.receive_json_from())["type"] == "typing"
        assert (await c_comm.receive_json_from())["type"] == "message"
        ev_read = await c_comm.receive_json_from()
        assert ev_read["type"] == "read"

        await c_comm.disconnect()
        await a_comm.disconnect()
        await q_comm.disconnect()
        await n_comm.disconnect()

    asyncio.run(run_ws())
