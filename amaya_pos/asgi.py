"""
ASGI config for amaya_pos project.
Supports both HTTP and WebSocket protocols.
"""

import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'amaya_pos.settings')

# Initialize Django ASGI application early to populate apps registry
django_asgi_app = get_asgi_application()

# Import routing after Django setup to avoid AppRegistryNotReady
from apps.orders.routing import websocket_urlpatterns

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": AuthMiddlewareStack(
        URLRouter(
            websocket_urlpatterns
        )
    ),
})
