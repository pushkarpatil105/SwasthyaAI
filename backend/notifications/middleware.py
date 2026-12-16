"""WebSocket authentication middleware using short-lived, single-use tickets."""

import logging
import uuid
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from django.db import transaction
from django.utils import timezone

from .models import WebSocketTicket

logger = logging.getLogger(__name__)


@database_sync_to_async
def _consume_ws_ticket(raw_ticket: str):
    if not raw_ticket:
        logger.warning("WebSocket connection missing ticket query parameter.")
        return AnonymousUser()
    try:
        ticket_uuid = uuid.UUID(raw_ticket)
    except (ValueError, TypeError):
        logger.warning("WebSocket connection provided malformed ticket UUID.")
        return AnonymousUser()

    now = timezone.now()
    with transaction.atomic():
        ticket = (
            WebSocketTicket.objects.select_for_update()
            .select_related("user")
            .filter(token=ticket_uuid, is_used=False, expires_at__gt=now)
            .first()
        )
        if ticket is None or not ticket.user.is_active:
            logger.warning("WebSocket ticket rejected (invalid, expired, already used, or inactive user).")
            return AnonymousUser()
        ticket.is_used = True
        ticket.save(update_fields=["is_used"])
        return ticket.user


class WebSocketTicketAuthMiddleware:
    """Authenticate WebSocket connections via `?ticket=<uuid>` (no JWT in URL)."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        query_string = scope.get("query_string", b"").decode("utf-8", errors="ignore")
        params = parse_qs(query_string)
        raw_ticket = params.get("ticket", [""])[0]
        scope["user"] = await _consume_ws_ticket(raw_ticket)
        return await self.inner(scope, receive, send)
