"""WebSocket URL routing for real-time inventory updates."""

from django.urls import path

from .consumers import InventoryUpdatesConsumer

websocket_urlpatterns = [
    path("ws/inventory/", InventoryUpdatesConsumer.as_asgi()),
]
