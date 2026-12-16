"""ASGI config for config project with HTTP and WebSocket routing."""

import os

from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

django_asgi_app = get_asgi_application()

from consultations.routing import websocket_urlpatterns as consultation_ws_patterns  # noqa: E402
from notifications.middleware import WebSocketTicketAuthMiddleware  # noqa: E402
from notifications.routing import websocket_urlpatterns as notification_ws_patterns  # noqa: E402

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": AllowedHostsOriginValidator(
            WebSocketTicketAuthMiddleware(
                URLRouter(notification_ws_patterns + consultation_ws_patterns)
            )
        ),
    }
)
