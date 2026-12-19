"""Persistent notifications and single-use WebSocket ticket models."""

import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class Notification(models.Model):
    """Persisted user notification (contains minimal non-sensitive text)."""

    class NotificationType(models.TextChoices):
        DOCTOR_REVIEW_REQUESTED = "DOCTOR_REVIEW_REQUESTED", "Doctor Review Requested"
        CONSULTATION_REQUESTED = "CONSULTATION_REQUESTED", "Consultation Requested"
        CONSULTATION_ACCEPTED = "CONSULTATION_ACCEPTED", "Consultation Accepted"
        CONSULTATION_DECLINED = "CONSULTATION_DECLINED", "Consultation Declined"
        CONSULTATION_CANCELLED = "CONSULTATION_CANCELLED", "Consultation Cancelled"
        CONSULTATION_COMPLETED = "CONSULTATION_COMPLETED", "Consultation Completed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=40,
        choices=NotificationType.choices,
    )
    title = models.CharField(max_length=150)
    message = models.CharField(max_length=500)
    related_consultation_id = models.UUIDField(null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"Notification({self.notification_type}, user={self.recipient_id})"


class WebSocketTicket(models.Model):
    """Short-lived (60s), single-use ticket for authenticating WebSocket connections."""

    token = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ws_tickets",
    )
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    @classmethod
    def issue_for_user(cls, user, ttl_seconds: int = 60) -> "WebSocketTicket":
        return cls.objects.create(
            user=user,
            expires_at=timezone.now() + timedelta(seconds=ttl_seconds),
        )
