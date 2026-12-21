"""Tests for Task 057 goods receipt workflow and inventory/batch synchronization."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.models import MedicineBatch
from apps.inventory.models import InventoryItem, Warehouse
from apps.procurement.models import PurchaseOrderStatus, Supplier
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_goods_receipt_partial_and_full_receiving_creates_batches():
    wh_mgr = User.objects.create_user(
        email="wh057@pharmatrack.test",
        password="StrongPassword123!",
        first_name="WH",
        last_name="Manager",
        role=RoleChoices.WAREHOUSE_MANAGER,
        is_active=True,
    )
    pharmacist = User.objects.create_user(
        email="pharm057@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="GRCAT057", name="Antibiotics")
    manufacturer = Manufacturer.objects.create(code="MFG057", name="BioMed")
    dosage = DosageForm.objects.create(code="CAP057", name="Capsule")
    medicine = Medicine.objects.create(
        sku="MED-057-1",
        brand_name="AzithroCare 057",
        generic_name="Azithromycin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="250mg",
        unit_price="16.00",
        reorder_level=20,
    )
    warehouse = Warehouse.objects.create(
        code="WH-057",
        name="Receiving Bay 057",
        city="Dallas",
        state="TX",
        country="USA",
    )
    supplier = Supplier.objects.create(
        code="SUP-057",
        name="SupplyChainRx",
        license_number="LIC-057",
        email="gr@supply057.test",
        is_approved=True,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)
    po_resp = client.post(
        "/api/v1/purchase-orders/",
        {
            "po_number": "PO-057-01",
            "supplier": str(supplier.id),
            "warehouse": str(warehouse.id),
            "expected_delivery_date": (date.today() + timedelta(days=5)).isoformat(),
            "items": [
                {"medicine": str(medicine.id), "quantity_ordered": 100, "unit_cost": "10.00"}
            ],
        },
        format="json",
    )
    po_id = po_resp.data["id"]
    po_item_id = po_resp.data["items"][0]["id"]
    client.post(f"/api/v1/purchase-orders/{po_id}/approve/")
    client.post(f"/api/v1/purchase-orders/{po_id}/dispatch/")

    today = date.today()
    client.force_authenticate(user=wh_mgr)

    # Partial receipt of 60 units
    gr1 = client.post(
        "/api/v1/goods-receipts/",
        {
            "receipt_number": "GRN-057-01",
            "purchase_order": po_id,
            "items": [
                {
                    "po_item": po_item_id,
                    "quantity_received": 60,
                    "batch_number": "BAT-GRN-057A",
                    "manufacturing_date": (today - timedelta(days=30)).isoformat(),
                    "expiry_date": (today + timedelta(days=365)).isoformat(),
                }
            ],
        },
        format="json",
    )
    assert gr1.status_code == status.HTTP_201_CREATED

    po_mid = client.get(f"/api/v1/purchase-orders/{po_id}/")
    assert po_mid.data["status"] == PurchaseOrderStatus.PARTIALLY_RECEIVED

    # Over-receipt (> 40 remaining) rejected with 409
    over = client.post(
        "/api/v1/goods-receipts/",
        {
            "receipt_number": "GRN-057-BAD",
            "purchase_order": po_id,
            "items": [
                {
                    "po_item": po_item_id,
                    "quantity_received": 50,
                    "batch_number": "BAT-GRN-BAD",
                    "manufacturing_date": (today - timedelta(days=10)).isoformat(),
                    "expiry_date": (today + timedelta(days=300)).isoformat(),
                }
            ],
        },
        format="json",
    )
    assert over.status_code == status.HTTP_409_CONFLICT

    # Remaining 40 units received
    gr2 = client.post(
        "/api/v1/goods-receipts/",
        {
            "receipt_number": "GRN-057-02",
            "purchase_order": po_id,
            "items": [
                {
                    "po_item": po_item_id,
                    "quantity_received": 40,
                    "batch_number": "BAT-GRN-057B",
                    "manufacturing_date": (today - timedelta(days=15)).isoformat(),
                    "expiry_date": (today + timedelta(days=400)).isoformat(),
                }
            ],
        },
        format="json",
    )
    assert gr2.status_code == status.HTTP_201_CREATED

    po_done = client.get(f"/api/v1/purchase-orders/{po_id}/")
    assert po_done.data["status"] == PurchaseOrderStatus.RECEIVED
    assert MedicineBatch.objects.filter(batch_number="BAT-GRN-057A").exists()
    assert MedicineBatch.objects.filter(batch_number="BAT-GRN-057B").exists()

    item = InventoryItem.objects.get(medicine=medicine, warehouse=warehouse, location=None)
    assert item.quantity_on_hand == 100
