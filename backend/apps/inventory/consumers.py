"""Django Channels WebSocket consumer for real-time inventory broadcasts."""

from __future__ import annotations

from typing import Any

from asgiref.sync import async_to_sync
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from channels.layers import get_channel_layer

INVENTORY_GROUP_NAME = "inventory_updates"


class InventoryUpdatesConsumer(AsyncJsonWebsocketConsumer):
    """Stream real-time stock movement notifications to connected dashboards."""

    async def connect(self) -> None:
        if self.channel_layer is not None:
            await self.channel_layer.group_add(INVENTORY_GROUP_NAME, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code: int) -> None:
        if self.channel_layer is not None:
            await self.channel_layer.group_discard(INVENTORY_GROUP_NAME, self.channel_name)

    async def inventory_event(self, event: dict[str, Any]) -> None:
        await self.send_json(event["payload"])


def broadcast_inventory_update(payload: dict[str, Any]) -> None:
    """Broadcast an inventory movement update if a channel layer is configured."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        INVENTORY_GROUP_NAME,
        {"type": "inventory.event", "payload": payload},
    )
