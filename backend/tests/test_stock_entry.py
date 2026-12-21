"""Tests for atomic stock entry operations and duplicate transaction rejection."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import InventoryItem, Warehouse, WarehouseLocation
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_stock_entry_increments_balance_and_blocks_duplicate_idempotency_key() -> None:
    """Verify stock entry creates/updates balance and prevents duplicate replay."""
    wh_mgr = User.objects.create_user(
        email="wh@pharmatrack.io", password="Pw123456!", role=RoleChoices.WAREHOUSE_MANAGER
    )
    cat = MedicineCategory.objects.create(name="Antibiotics", code="ABX")
    mfg = Manufacturer.objects.create(name="Apex", code="APX", country="India")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    med = Medicine.objects.create(
        sku="SKU-CIP-500",
        generic_name="Ciprofloxacin",
        brand_name="CiproCare",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="500 mg",
        unit_price=Decimal("7.50"),
    )
    wh = Warehouse.objects.create(
        code="WH-NORTH", name="North Hub", address="1 Way", city="Seattle", country="USA"
    )
    loc = WarehouseLocation.objects.create(warehouse=wh, code="BIN-A1", zone_name="Zone A")

    client = APIClient()
    client.force_authenticate(user=wh_mgr)
    url = reverse("inventory:stock-entry")

    res1 = client.post(
        url,
        {
            "medicine": str(med.id),
            "warehouse": str(wh.id),
            "location": str(loc.id),
            "quantity": 120,
            "reference_number": "PO-1001",
            "idempotency_key": "entry-1001",
        },
        format="json",
    )
    assert res1.status_code == status.HTTP_201_CREATED
    assert res1.json()["data"]["balance_after"] == 120

    # Duplicate idempotency key must return 409 Conflict
    dup_res = client.post(
        url,
        {
            "medicine": str(med.id),
            "warehouse": str(wh.id),
            "location": str(loc.id),
            "quantity": 120,
            "idempotency_key": "entry-1001",
        },
        format="json",
    )
    assert dup_res.status_code == status.HTTP_409_CONFLICT
    item = InventoryItem.objects.get(medicine=med, warehouse=wh, location=loc)
    assert item.quantity_on_hand == 120
