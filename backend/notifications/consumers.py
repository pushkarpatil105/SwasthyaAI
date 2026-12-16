"""Private WebSocket consumer for per-user consultation notifications."""

import json
import logging

from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async
from time import monotonic

from .presence import record_presence

from .services import user_notification_group

logger = logging.getLogger(__name__)

MAX_WS_PAYLOAD_BYTES = 1024


class NotificationConsumer(AsyncWebsocketConsumer):
    """Receive-only private notification stream for the authenticated user."""

    async def connect(self):
        user = self.scope.get("user")
        if user is None or not user.is_authenticated or not user.is_active:
            logger.warning("Notification WS rejected: unauthenticated or inactive user.")
            await self.close(code=4001)
            return

        # Group name is derived strictly on the server from authenticated user ID.
        self.user_id = user.id
        self.group_name = user_notification_group(user.id)
        try:
            await self.channel_layer.group_add(self.group_name, self.channel_name)
        except Exception as exc:
            logger.exception("Notification WS Redis group_add failed for %s: %s", self.group_name, exc)
            await self.close(code=1011)
            return
        await self.accept()
        self.last_heartbeat = monotonic()
        await sync_to_async(record_presence)(user)
        logger.info("Notification WS accepted for user_id=%s group=%s", self.user_id, self.group_name)

    async def disconnect(self, close_code):
        group_name = getattr(self, "group_name", None)
        user_id = getattr(self, "user_id", None)
        logger.info("Notification WS disconnected user_id=%s code=%s", user_id, close_code)
        if group_name:
            try:
                await self.channel_layer.group_discard(group_name, self.channel_name)
            except Exception as exc:
                logger.exception("Notification WS Redis group_discard failed for %s: %s", group_name, exc)

    async def receive(self, text_data=None, bytes_data=None):
        if bytes_data is not None or not text_data or len(text_data.encode("utf-8")) > MAX_WS_PAYLOAD_BYTES:
            await self.send(text_data=json.dumps({"error": "Invalid or oversized message."}))
            return

        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({"error": "Malformed JSON."}))
            return

        # Clients cannot trigger notifications or consultation actions over WebSocket.
        if isinstance(data, dict) and data.get("type") == "ping":
            await self.send(text_data=json.dumps({"type": "pong"}))
            if monotonic() - self.last_heartbeat >= 15:
                self.last_heartbeat = monotonic()
                await sync_to_async(record_presence)(self.scope["user"])
            return

        await self.send(
            text_data=json.dumps({"error": "Unsupported WebSocket command."})
        )

    async def notification_event(self, event):
        await self.send(text_data=json.dumps(event["payload"]))
