"""REST API views for notification history, read state, and WebSocket tickets."""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification, WebSocketTicket
from .serializers import NotificationSerializer


class NotificationListView(APIView):
    """GET /api/notifications/ — List authenticated user's notifications (newest first)."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        qs = Notification.objects.filter(recipient=request.user).order_by("-created_at")
        limit_raw = request.query_params.get("limit")
        if limit_raw is not None:
            try:
                limit = int(limit_raw)
                if limit < 1 or limit > 100:
                    raise ValueError
            except ValueError:
                return Response(
                    {"limit": "limit must be an integer between 1 and 100."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            qs = qs[:limit]
        else:
            qs = qs[:50]
        return Response(NotificationSerializer(qs, many=True).data, status=status.HTTP_200_OK)


class NotificationUnreadCountView(APIView):
    """GET /api/notifications/unread-count/ — Unread notification count for current user."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        count = Notification.objects.filter(recipient=request.user, is_read=False).count()
        return Response({"unread_count": count}, status=status.HTTP_200_OK)


class NotificationMarkReadView(APIView):
    """POST /api/notifications/<notification_id>/read/ — Mark owned notification read."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, notification_id) -> Response:
        notification = get_object_or_404(
            Notification,
            id=notification_id,
            recipient=request.user,
        )
        if not notification.is_read:
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save(update_fields=["is_read", "read_at"])
        return Response(NotificationSerializer(notification).data, status=status.HTTP_200_OK)


class NotificationMarkAllReadView(APIView):
    """POST /api/notifications/read-all/ — Mark all owned unread notifications read."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        updated = Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).update(is_read=True, read_at=timezone.now())
        return Response({"marked_read": updated}, status=status.HTTP_200_OK)


class WebSocketTicketView(APIView):
    """POST /api/notifications/ws-ticket/ — Issue a 60s single-use WebSocket auth ticket."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        ticket = WebSocketTicket.issue_for_user(request.user, ttl_seconds=60)
        return Response(
            {"ticket": str(ticket.token), "expires_in": 60},
            status=status.HTTP_201_CREATED,
        )
