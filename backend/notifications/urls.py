"""URL routes for notifications and WebSocket ticket issuance."""

from django.urls import path

from .views import (
    NotificationListView,
    NotificationMarkAllReadView,
    NotificationMarkReadView,
    NotificationUnreadCountView,
    WebSocketTicketView,
)

urlpatterns = [
    path("", NotificationListView.as_view(), name="notification-list"),
    path("unread-count/", NotificationUnreadCountView.as_view(), name="notification-unread-count"),
    path("read-all/", NotificationMarkAllReadView.as_view(), name="notification-read-all"),
    path("<uuid:notification_id>/read/", NotificationMarkReadView.as_view(), name="notification-mark-read"),
    path("ws-ticket/", WebSocketTicketView.as_view(), name="notification-ws-ticket"),
]
