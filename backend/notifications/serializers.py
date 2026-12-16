"""Serializers for user notifications."""

from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    """Read-only serializer for persisted notifications."""

    class Meta:
        model = Notification
        fields = (
            "id",
            "notification_type",
            "title",
            "message",
            "related_consultation_id",
            "is_read",
            "created_at",
            "read_at",
        )
        read_only_fields = fields
