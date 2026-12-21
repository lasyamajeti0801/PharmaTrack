"""Tests for Task 068 order cancellation and customer return restocking/quarantine."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.models import BatchStatus
from apps.batches.services import register_batch
from apps.inventory.models import InventoryItem, Warehouse
from apps.orders.models import PharmacyCustomer, ReturnStatus, SalesOrderStatus
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_order_cancellation_releases_reservation_and_returns_restock_or_quarantine():
    pharmacist = User.objects.create_user(
        email="pharm068@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    qc = User.objects.create_user(
        email="qc068@pharmatrack.test",
        password="StrongPassword123!",
        first_name="QC",
        last_name="Inspector",
        role=RoleChoices.QC_OFFICER,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="RETCAT068", name="General")
    manufacturer = Manufacturer.objects.create(code="MFG068", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB068", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-068-1",
        brand_name="CareTab 068",
        generic_name="Metformin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="10.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-068",
        name="Return Hub 068",
        city="Denver",
        state="CO",
        country="USA",
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-068",
        name="MileHigh Pharmacy",
        pharmacy_license="LIC-068",
        email="rx@milehigh068.test",
        is_verified=True,
    )

    today = date.today()
    batch = register_batch(
        batch_number="BAT-068-A",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=20),
        expiry_date=today + timedelta(days=240),
        initial_quantity=50,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)

    # Order 1: Reserved -> Cancelled releases reservation
    so1 = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-068-CANCEL",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 20}],
        },
        format="json",
    )
    so1_id = so1.data["id"]
    client.post(f"/api/v1/sales-orders/{so1_id}/approve/")
    client.post(f"/api/v1/sales-orders/{so1_id}/reserve/")

    cancel_resp = client.post(
        f"/api/v1/sales-orders/{so1_id}/cancel/",
        {"reason": "Pharmacy closed for renovation"},
        format="json",
    )
    assert cancel_resp.status_code == status.HTTP_200_OK
    assert cancel_resp.data["data"]["status"] == SalesOrderStatus.CANCELLED
    item = InventoryItem.objects.get(medicine=medicine, warehouse=warehouse, location=None)
    assert item.reserved_quantity == 0
    assert item.available_quantity == 50

    # Order 2: Shipped -> Cannot cancel; Intact return restocks; Damaged return quarantines
    so2 = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-068-RET",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 30}],
        },
        format="json",
    )
    so2_id = so2.data["id"]
    client.post(f"/api/v1/sales-orders/{so2_id}/approve/")
    client.post(
        "/api/v1/shipments/",
        {"shipment_number": "SHP-068-01", "sales_order": so2_id, "carrier_name": "MedFleet"},
        format="json",
    )
    shipped_cancel = client.post(f"/api/v1/sales-orders/{so2_id}/cancel/")
    assert shipped_cancel.status_code == status.HTTP_409_CONFLICT

    client.force_authenticate(user=qc)
    ret_intact = client.post(
        "/api/v1/returns/",
        {
            "return_number": "RET-068-01",
            "sales_order": so2_id,
            "batch": str(batch.id),
            "quantity_returned": 10,
            "condition": "intact",
            "reason": "Unopened surplus stock",
        },
        format="json",
    )
    assert ret_intact.status_code == status.HTTP_201_CREATED
    assert ret_intact.data["status"] == ReturnStatus.RESTOCKED
    assert ret_intact.data["restocked"] is True

    item.refresh_from_db()
    batch.refresh_from_db()
    assert item.quantity_on_hand == 30
    assert batch.quantity_remaining == 30
    assert batch.status == BatchStatus.ACTIVE

    ret_dmg = client.post(
        "/api/v1/returns/",
        {
            "return_number": "RET-068-02",
            "sales_order": so2_id,
            "batch": str(batch.id),
            "quantity_returned": 5,
            "condition": "damaged",
            "reason": "Seal broken in transit",
        },
        format="json",
    )
    assert ret_dmg.status_code == status.HTTP_201_CREATED
    assert ret_dmg.data["status"] == ReturnStatus.QUARANTINED
    assert ret_dmg.data["restocked"] is False
    item.refresh_from_db()
    assert item.quantity_on_hand == 30
