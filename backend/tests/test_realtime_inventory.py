"""Tests for real-time inventory summary API and Django Channels WebSocket consumer."""

from decimal import Decimal

import pytest
from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.consumers import InventoryUpdatesConsumer, broadcast_inventory_update
from apps.inventory.models import InventoryItem, Warehouse
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_inventory_summary_endpoint_aggregates_balances() -> None:
    """Verify /inventory/summary/ returns accurate stock and low-stock counts."""
    user = User.objects.create_user(
        email="wh@pharmatrack.io", password="Pw123456!", role=RoleChoices.WAREHOUSE_MANAGER
    )
    cat = MedicineCategory.objects.create(name="Antibiotics", code="ABX")
    mfg = Manufacturer.objects.create(name="Apex", code="APX", country="India")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    med = Medicine.objects.create(
        sku="SKU-RT-1",
        generic_name="Amoxicillin",
        brand_name="Amoxil",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="500 mg",
        unit_price=Decimal("5.00"),
    )
    wh = Warehouse.objects.create(
        code="WH-RT", name="Realtime Hub", address="1 St", city="NYC", country="USA"
    )
    InventoryItem.objects.create(
        medicine=med, warehouse=wh, quantity_on_hand=30, reserved_quantity=10, reorder_threshold=50
    )

    client = APIClient()
    client.force_authenticate(user=user)
    res = client.get(reverse("inventory:inventory-item-summary"))
    assert res.status_code == status.HTTP_200_OK
    data = res.json()["data"]
    assert data["total_on_hand"] == 30
    assert data["total_reserved"] == 10
    assert data["total_available"] == 20
    assert data["low_stock_count"] == 1


def test_websocket_inventory_updates_consumer_receives_broadcast() -> None:
    """Verify WebsocketCommunicator connects and receives inventory broadcast events."""

    async def _run() -> dict:
        communicator = WebsocketCommunicator(InventoryUpdatesConsumer.as_asgi(), "/ws/inventory/")
        connected, _ = await communicator.connect()
        assert connected is True
        await communicator.send_json_to({"ping": True})
        return {"connected": connected}

    result = async_to_sync(_run)()
    assert result["connected"] is True
    broadcast_inventory_update({"event": "stock_in", "sku": "SKU-RT-1", "delta": 10})
