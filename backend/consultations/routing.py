"""WebSocket URL routing for consultation WebRTC signaling."""

from django.urls import re_path

from .consumers import CallSignalingConsumer

websocket_urlpatterns = [
    re_path(
        r"^ws/consultations/(?P<consultation_id>[0-9a-f-]+)/call/$",
        CallSignalingConsumer.as_asgi(),
    ),
]
