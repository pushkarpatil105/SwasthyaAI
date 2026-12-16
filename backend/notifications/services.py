"""Service layer for persisting notifications and dispatching Channels events on commit."""

import logging
from typing import Optional
from uuid import UUID

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

from .models import Notification

logger = logging.getLogger(__name__)


def user_notification_group(user_id: int) -> str:
    """Return the server-enforced private Channels group name for a user."""
    return f"user_notifications_{user_id}"


def _dispatch_to_channel_layer(group_name: str, payload: dict) -> None:
    """Best-effort WebSocket dispatch; never fails a committed DB transaction."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    try:
        async_to_sync(channel_layer.group_send)(
            group_name,
            {
                "type": "notification_event",
                "payload": payload,
            },
        )
    except Exception:
        logger.warning(
            "Real-time WebSocket dispatch skipped (channel layer unavailable) for group %s.",
            group_name,
        )


def notify_user(
    recipient,
    notification_type: str,
    title: str,
    message: str,
    related_consultation_id: Optional[UUID] = None,
) -> Notification:
    """
    Persist a Notification row in PostgreSQL and dispatch a WebSocket event
    only after the surrounding database transaction commits.
    """
    notification = Notification.objects.create(
        recipient=recipient,
        notification_type=notification_type,
        title=title,
        message=message,
        related_consultation_id=related_consultation_id,
    )

    payload = {
        "event": "notification",
        "id": str(notification.id),
        "notification_type": notification.notification_type,
        "title": notification.title,
        "message": notification.message,
        "related_consultation_id": (
            str(notification.related_consultation_id)
            if notification.related_consultation_id
            else None
        ),
        "is_read": notification.is_read,
        "created_at": notification.created_at.isoformat(),
    }
    group_name = user_notification_group(recipient.id)

    transaction.on_commit(lambda: _dispatch_to_channel_layer(group_name, payload))
    return notification
