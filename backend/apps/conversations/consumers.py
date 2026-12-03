import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from apps.properties.permissions import ROLE_ADMIN, ROLE_AGENT, _role_of

from .models import Conversation, SenderType
from .services import append_message, can_access_conversation, mark_messages_read


class ConversationConsumer(AsyncWebsocketConsumer):
    """WebSocket `/ws/conversations/{id}/` para chat, typing y confirmaciones de lectura."""

    async def connect(self):
        self.conversation_id = self.scope["url_route"]["kwargs"]["conversation_id"]
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4401)
            return

        allowed = await self._check_access(user, self.conversation_id)
        if not allowed:
            await self.close(code=4403)
            return

        self.group_name = f"conversation_{self.conversation_id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            return
        action = data.get("type")
        user = self.scope["user"]
        role = _role_of(user)

        if action == "typing":
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "chat.typing",
                    "payload": {
                        "conversation_id": self.conversation_id,
                        "user_id": str(user.pk),
                        "is_typing": bool(data.get("is_typing", True)),
                    },
                },
            )
        elif action == "message.read":
            await self._mark_read(self.conversation_id, role or "CLIENTE")
        elif action == "message.send":
            content = str(data.get("content", "")).strip()
            if content:
                sender_type = SenderType.AGENT if role in (ROLE_AGENT, ROLE_ADMIN) else SenderType.CLIENT
                await self._save_and_broadcast(self.conversation_id, user, sender_type, content)

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({"type": "message", "data": event["payload"]}))

    async def chat_typing(self, event):
        await self.send(text_data=json.dumps({"type": "typing", "data": event["payload"]}))

    async def chat_read(self, event):
        await self.send(text_data=json.dumps({"type": "read", "data": event["payload"]}))

    async def chat_closed(self, event):
        await self.send(text_data=json.dumps({"type": "closed", "data": event["payload"]}))

    @database_sync_to_async
    def _check_access(self, user, conv_id):
        conv = Conversation.objects.filter(pk=conv_id).first()
        return conv is not None and can_access_conversation(user, conv)

    @database_sync_to_async
    def _mark_read(self, conv_id, role):
        conv = Conversation.objects.filter(pk=conv_id).first()
        if conv:
            mark_messages_read(conv, role)

    @database_sync_to_async
    def _save_and_broadcast(self, conv_id, user, sender_type, content):
        conv = Conversation.objects.filter(pk=conv_id).first()
        if conv:
            append_message(conversation=conv, sender=user, sender_type=sender_type, content=content)


class AgentQueueConsumer(AsyncWebsocketConsumer):
    """WebSocket `/ws/agent/queue/` para alertas de clientes esperando agente."""

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated or _role_of(user) not in (ROLE_AGENT, ROLE_ADMIN):
            await self.close(code=4403)
            return
        self.group_name = "agent_queue"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def queue_updated(self, event):
        await self.send(text_data=json.dumps({"type": "queue.updated", "data": event["payload"]}))
