"""Tests for Task 065 shipment creation and atomic inventory/batch dispatch."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.models import BatchStatus
from apps.batches.services import register_batch
from apps.inventory.models import InventoryItem, TransactionType, Warehouse
from apps.orders.models import PharmacyCustomer, SalesOrderStatus, ShipmentStatus
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_create_shipment_dispatches_stock_and_marks_batch_depleted():
    wh_mgr = User.objects.create_user(
        email="wh065@pharmatrack.test",
        password="StrongPassword123!",
        first_name="WH",
        last_name="Manager",
        role=RoleChoices.WAREHOUSE_MANAGER,
        is_active=True,
    )
    pharmacist = User.objects.create_user(
        email="pharm065@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="SHPCAT065", name="Cold Chain")
    manufacturer = Manufacturer.objects.create(code="MFG065", name="CryoMed")
    dosage = DosageForm.objects.create(code="VIAL065", name="Vial")
    medicine = Medicine.objects.create(
        sku="MED-065-1",
        brand_name="CryoBio 065",
        generic_name="Adalimumab",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="40mg",
        unit_price="120.00",
        cold_chain_required=True,
        reorder_level=5,
    )
    warehouse = Warehouse.objects.create(
        code="WH-065",
        name="Cold Dispatch 065",
        city="Chicago",
        state="IL",
        country="USA",
        supports_cold_chain=True,
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-065",
        name="NorthShore Specialty Pharmacy",
        pharmacy_license="LIC-065",
        email="rx@northshore065.test",
        is_verified=True,
    )

    today = date.today()
    batch = register_batch(
        batch_number="BAT-065-A",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=15),
        expiry_date=today + timedelta(days=180),
        initial_quantity=20,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)
    so = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-065-01",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 20}],
        },
        format="json",
    )
    so_id = so.data["id"]
    client.post(f"/api/v1/sales-orders/{so_id}/approve/")

    client.force_authenticate(user=wh_mgr)
    ship = client.post(
        "/api/v1/shipments/",
        {
            "shipment_number": "shp-065-01",
            "sales_order": so_id,
            "carrier_name": "CryoExpress Logistics",
            "tracking_number": "TRK-065-999",
        },
        format="json",
    )
    assert ship.status_code == status.HTTP_201_CREATED
    assert ship.data["shipment_number"] == "SHP-065-01"
    assert ship.data["status"] == ShipmentStatus.IN_TRANSIT
    assert ship.data["cold_chain_container"] is True

    batch.refresh_from_db()
    assert batch.quantity_remaining == 0
    assert batch.status == BatchStatus.DEPLETED

    item = InventoryItem.objects.get(medicine=medicine, warehouse=warehouse, location=None)
    assert item.quantity_on_hand == 0
    assert item.reserved_quantity == 0
    assert item.transactions.filter(
        transaction_type=TransactionType.STOCK_OUT, reference_number="SHP-065-01"
    ).exists()

    so_check = client.get(f"/api/v1/sales-orders/{so_id}/")
    assert so_check.data["status"] == SalesOrderStatus.SHIPPED
