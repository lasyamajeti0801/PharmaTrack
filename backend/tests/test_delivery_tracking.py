"""Tests for Task 066 delivery status tracking checkpoints."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.services import register_batch
from apps.inventory.models import Warehouse
from apps.orders.models import PharmacyCustomer, SalesOrderStatus, ShipmentStatus
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_delivery_tracking_checkpoints_and_delivered_transition():
    distributor = User.objects.create_user(
        email="dist066@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fleet",
        last_name="Driver",
        role=RoleChoices.DISTRIBUTOR,
        is_active=True,
    )
    pharmacist = User.objects.create_user(
        email="pharm066@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="TRKCAT066", name="Cardiology")
    manufacturer = Manufacturer.objects.create(code="MFG066", name="HeartLab")
    dosage = DosageForm.objects.create(code="TAB066", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-066-1",
        brand_name="CardioTrack 066",
        generic_name="Metoprolol",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="50mg",
        unit_price="12.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-066",
        name="Hub 066",
        city="Boston",
        state="MA",
        country="USA",
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-066",
        name="Beacon Care 066",
        pharmacy_license="LIC-066",
        email="rx@beacon066.test",
        is_verified=True,
    )

    today = date.today()
    register_batch(
        batch_number="BAT-066-A",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=20),
        expiry_date=today + timedelta(days=180),
        initial_quantity=30,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)
    so = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-066-01",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 10}],
        },
        format="json",
    )
    so_id = so.data["id"]
    client.post(f"/api/v1/sales-orders/{so_id}/approve/")

    client.force_authenticate(user=distributor)
    ship = client.post(
        "/api/v1/shipments/",
        {
            "shipment_number": "SHP-066-01",
            "sales_order": so_id,
            "carrier_name": "MedCourier",
        },
        format="json",
    )
    ship_id = ship.data["id"]

    step1 = client.post(
        f"/api/v1/shipments/{ship_id}/update-status/",
        {
            "status": ShipmentStatus.OUT_FOR_DELIVERY,
            "location_name": "Worcester Regional Hub",
            "temperature_celsius": "20.50",
            "notes": "Loaded onto local delivery van",
        },
        format="json",
    )
    assert step1.status_code == status.HTTP_200_OK
    assert step1.data["data"]["status"] == ShipmentStatus.OUT_FOR_DELIVERY

    step2 = client.post(
        f"/api/v1/shipments/{ship_id}/update-status/",
        {
            "status": ShipmentStatus.DELIVERED,
            "location_name": "Beacon Care Pharmacy Receiving",
            "notes": "Received at clinic dock",
        },
        format="json",
    )
    assert step2.status_code == status.HTTP_200_OK
    assert step2.data["data"]["delivered_at"] is not None

    tracking = client.get(f"/api/v1/shipments/{ship_id}/tracking/")
    assert tracking.status_code == status.HTTP_200_OK
    assert len(tracking.data["data"]["checkpoints"]) == 3

    so_done = client.get(f"/api/v1/sales-orders/{so_id}/")
    assert so_done.data["status"] == SalesOrderStatus.DELIVERED
