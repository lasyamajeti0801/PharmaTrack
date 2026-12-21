"""Tests for Task 064 FEFO stock reservation and release workflows."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.services import register_batch
from apps.inventory.models import InventoryItem, TransactionType, Warehouse
from apps.orders.models import OrderBatchReservation, PharmacyCustomer, SalesOrderStatus
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_sales_order_fefo_stock_reservation_and_release():
    pharmacist = User.objects.create_user(
        email="pharm064@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="RESCAT064", name="Respiratory")
    manufacturer = Manufacturer.objects.create(code="MFG064", name="AirCare")
    dosage = DosageForm.objects.create(code="INH064", name="Inhaler")
    medicine = Medicine.objects.create(
        sku="MED-064-1",
        brand_name="AirEasy 064",
        generic_name="Budesonide",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="200mcg",
        unit_price="25.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-064",
        name="Reserve WH 064",
        city="Boston",
        state="MA",
        country="USA",
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-064",
        name="Beacon Pharmacy",
        pharmacy_license="LIC-064",
        email="orders@beacon064.test",
        is_verified=True,
    )

    today = date.today()
    b_early = register_batch(
        batch_number="BAT-064-EARLY",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=60),
        expiry_date=today + timedelta(days=90),
        initial_quantity=20,
        performed_by=pharmacist,
    )
    b_late = register_batch(
        batch_number="BAT-064-LATE",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=300),
        initial_quantity=30,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)
    so = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-064-01",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 25}],
        },
        format="json",
    )
    so_id = so.data["id"]
    client.post(f"/api/v1/sales-orders/{so_id}/approve/")

    res_resp = client.post(f"/api/v1/sales-orders/{so_id}/reserve/")
    assert res_resp.status_code == status.HTTP_200_OK
    assert res_resp.data["data"]["status"] == SalesOrderStatus.RESERVED

    item = InventoryItem.objects.get(medicine=medicine, warehouse=warehouse, location=None)
    assert item.quantity_on_hand == 50
    assert item.reserved_quantity == 25
    assert item.available_quantity == 25

    reservations = list(
        OrderBatchReservation.objects.filter(sales_order_item__sales_order_id=so_id).order_by(
            "batch__expiry_date"
        )
    )
    assert [(r.batch.batch_number, r.quantity_reserved) for r in reservations] == [
        (b_early.batch_number, 20),
        (b_late.batch_number, 5),
    ]

    # Release restores available quantity cleanly
    rel_resp = client.post(f"/api/v1/sales-orders/{so_id}/release/")
    assert rel_resp.status_code == status.HTTP_200_OK
    assert rel_resp.data["data"]["status"] == SalesOrderStatus.APPROVED
    item.refresh_from_db()
    assert item.reserved_quantity == 0
    assert item.available_quantity == 50
    assert item.transactions.filter(transaction_type=TransactionType.RELEASE).exists()
