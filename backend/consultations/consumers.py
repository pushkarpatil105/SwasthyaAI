"""Authorized WebRTC signaling WebSocket consumer for one-to-one consultation calls."""

import json
import logging
import time
import uuid
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from .call_service import (
    CallAccessError,
    authorize_call_participant,
    check_call_access,
    expire_stale_ringing_sessions,
    transition_call_session,
)
from .models import CallSession

logger = logging.getLogger(__name__)

MAX_SIGNAL_BYTES = 16384  # 16 KB
RATE_WINDOW_SECONDS = 10.0
RATE_MAX_MESSAGES = 120

ALLOWED_SIGNAL_TYPES = {
    "CALL_INVITE",
    "CALL_ACCEPT",
    "CALL_REJECT",
    "OFFER",
    "ANSWER",
    "ICE_CANDIDATE",
    "CALL_END",
}


def call_room_group(consultation_id: str) -> str:
    """Server-derived private signaling group for a single consultation."""
    return f"call_room_{consultation_id}"


@database_sync_to_async
def _authorize_ws_call(user, consultation_id: str):
    return authorize_call_participant(user, consultation_id)


@database_sync_to_async
def _validate_active_session(user, consultation_id: str, session_id: str):
    try:
        sid = uuid.UUID(str(session_id))
    except (ValueError, TypeError):
        return None
    # One read per signal, including fresh participant permissions. Avoid writes
    # for every ICE candidate and opening two database connections per message.
    session = CallSession.objects.select_related(
        "consultation__patient", "consultation__doctor__user", "consultation__slot",
    ).filter(
        id=sid,
        consultation_id=consultation_id,
    ).first()
    if session is None:
        return None
    check_call_access(user, session.consultation)
    if session.status not in {CallSession.CallStatus.RINGING, CallSession.CallStatus.CONNECTED}:
        return None
    now = timezone.now()
    if ((session.status == CallSession.CallStatus.RINGING and
         session.started_at < now - timedelta(seconds=settings.CALL_RING_TIMEOUT_SECONDS)) or
        (session.connected_at and session.connected_at < now - timedelta(minutes=settings.CALL_MAX_DURATION_MINUTES))):
        expire_stale_ringing_sessions(session.consultation)
        return None
    return session


_transition_ws_session = database_sync_to_async(transition_call_session)


class CallSignalingConsumer(AsyncWebsocketConsumer):
    """Private WebRTC signaling relay between the two consultation participants."""

    async def connect(self):
        user = self.scope.get("user")
        if user is None or not user.is_authenticated or not user.is_active:
            logger.warning("Call WS rejected: unauthenticated or inactive user.")
            await self.close(code=4001)
            return

        self.consultation_id = str(self.scope["url_route"]["kwargs"]["consultation_id"])
        try:
            await _authorize_ws_call(user, self.consultation_id)
        except CallAccessError as exc:
            logger.warning(
                "Call WS rejected for user_id=%s consultation_id=%s: %s",
                user.id,
                self.consultation_id,
                exc,
            )
            await self.close(code=4003)
            return
        except Exception as exc:
            logger.exception(
                "Call WS unexpected auth error for user_id=%s consultation_id=%s: %s",
                user.id,
                self.consultation_id,
                exc,
            )
            await self.close(code=1011)
            return

        self.user = user
        self.room_group = call_room_group(self.consultation_id)
        self._msg_timestamps: list[float] = []
        try:
            await self.channel_layer.group_add(self.room_group, self.channel_name)
        except Exception as exc:
            logger.exception("Redis group_add failed for %s: %s", self.room_group, exc)
            await self.close(code=1011)
            return
        await self.accept()
        logger.info(
            "Call WS accepted user_id=%s consultation_id=%s group=%s",
            self.user.id,
            self.consultation_id,
            self.room_group,
        )

    async def disconnect(self, close_code):
        room_group = getattr(self, "room_group", None)
        user_id = getattr(getattr(self, "user", None), "id", None)
        consultation_id = getattr(self, "consultation_id", None)
        logger.info(
            "Call WS disconnected user_id=%s consultation_id=%s code=%s",
            user_id,
            consultation_id,
            close_code,
        )
        if not room_group:
            return
        # Do NOT terminate active CallSessions on transient WS disconnects:
        # peers can reconnect signaling with a fresh ticket while WebRTC media stays up.
        try:
            await self.channel_layer.group_discard(room_group, self.channel_name)
        except Exception as exc:
            logger.exception("Redis group_discard failed for %s: %s", room_group, exc)

    async def receive(self, text_data=None, bytes_data=None):
        if bytes_data is not None or not text_data or len(text_data.encode("utf-8")) > MAX_SIGNAL_BYTES:
            await self.send(text_data=json.dumps({"error": "Invalid or oversized signaling payload."}))
            return

        now = time.monotonic()
        self._msg_timestamps = [t for t in self._msg_timestamps if now - t < RATE_WINDOW_SECONDS]
        if len(self._msg_timestamps) >= RATE_MAX_MESSAGES:
            await self.send(text_data=json.dumps({"error": "Rate limit exceeded."}))
            return
        self._msg_timestamps.append(now)

        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({"error": "Malformed JSON."}))
            return

        if not isinstance(data, dict):
            await self.send(text_data=json.dumps({"error": "Payload must be a JSON object."}))
            return

        msg_type = data.get("type")
        if msg_type == "PING":
            await self.send(text_data=json.dumps({"type": "PONG"}))
            return

        if msg_type not in ALLOWED_SIGNAL_TYPES:
            await self.send(text_data=json.dumps({"error": "Unsupported signaling message type."}))
            return

        # Re-check participant & doctor verification status on every signaling step
        session_id = data.get("session_id")
        try:
            session = await _validate_active_session(self.user, self.consultation_id, session_id)
        except CallAccessError as exc:
            logger.warning(
                "Call WS authorization revoked mid-session user_id=%s consultation_id=%s: %s",
                self.user.id,
                self.consultation_id,
                exc,
            )
            await self.send(text_data=json.dumps({"error": str(exc)}))
            await self.close(code=4003)
            return

        if session is None:
            logger.warning(
                "Call WS session validation failed user_id=%s consultation_id=%s session_id=%s",
                self.user.id,
                self.consultation_id,
                session_id,
            )
            await self.send(text_data=json.dumps({"error": "No active or valid call session."}))
            return

        # Validate per-type schema and strip any spoofed sender_id/recipient_id
        clean_payload = {
            "type": msg_type,
            "session_id": str(session.id),
            "sender_id": self.user.id,
            "sender_role": self.user.role,
        }

        if msg_type in {"OFFER", "ANSWER"}:
            sdp = data.get("sdp")
            if not isinstance(sdp, dict) or not isinstance(sdp.get("sdp"), str) or not isinstance(sdp.get("type"), str):
                await self.send(text_data=json.dumps({"error": "Invalid SDP payload."}))
                return
            clean_payload["sdp"] = {"type": sdp["type"], "sdp": sdp["sdp"]}
        elif msg_type == "ICE_CANDIDATE":
            cand = data.get("candidate")
            if not isinstance(cand, dict) or not isinstance(cand.get("candidate"), str):
                await self.send(text_data=json.dumps({"error": "Invalid ICE candidate payload."}))
                return
            clean_payload["candidate"] = cand
        elif msg_type in {"CALL_ACCEPT", "CALL_REJECT", "CALL_END"}:
            target, reason = {
                "CALL_ACCEPT": (CallSession.CallStatus.CONNECTED, ""),
                "CALL_REJECT": (CallSession.CallStatus.ENDED, "rejected"),
                "CALL_END": (CallSession.CallStatus.ENDED, "ended"),
            }[msg_type]
            try:
                await _transition_ws_session(session.id, self.consultation_id, target, reason, actor=self.user)
            except ValueError as exc:
                await self.send(text_data=json.dumps({"error": str(exc)}))
                return

        try:
            await self.channel_layer.group_send(
                self.room_group,
                {
                    "type": "signal_message",
                    "sender_channel": self.channel_name,
                    "payload": clean_payload,
                },
            )
        except Exception as exc:
            logger.exception("Redis group_send failed for %s: %s", self.room_group, exc)
            await self.send(text_data=json.dumps({"error": "Signaling relay temporarily unavailable."}))

    async def signal_message(self, event):
        # Never echo signaling messages back to the sender
        if event.get("sender_channel") == self.channel_name:
            return
        await self.send(text_data=json.dumps(event["payload"]))
