"""Tests for Task 069 Proof of Delivery capture and digest verification."""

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
def test_proof_of_delivery_capture_completes_shipment_and_blocks_duplicates():
    distributor = User.objects.create_user(
        email="dist069@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fleet",
        last_name="Driver",
        role=RoleChoices.DISTRIBUTOR,
        is_active=True,
    )
    pharmacist = User.objects.create_user(
        email="pharm069@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="PODCAT069", name="Cardiology")
    manufacturer = Manufacturer.objects.create(code="MFG069", name="HeartLab")
    dosage = DosageForm.objects.create(code="TAB069", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-069-1",
        brand_name="CardioSign 069",
        generic_name="Clopidogrel",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="75mg",
        unit_price="18.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-069",
        name="North WH 069",
        city="Boston",
        state="MA",
        country="USA",
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-069",
        name="Harbor Rx 069",
        pharmacy_license="LIC-069",
        email="rx@harbor069.test",
        is_verified=True,
    )

    today = date.today()
    register_batch(
        batch_number="BAT-069-A",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=20),
        expiry_date=today + timedelta(days=200),
        initial_quantity=25,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)
    so = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-069-01",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 15}],
        },
        format="json",
    )
    so_id = so.data["id"]
    client.post(f"/api/v1/sales-orders/{so_id}/approve/")

    client.force_authenticate(user=distributor)
    ship = client.post(
        "/api/v1/shipments/",
        {"shipment_number": "SHP-069-01", "sales_order": so_id, "carrier_name": "MedCourier"},
        format="json",
    )
    ship_id = ship.data["id"]

    pod = client.post(
        f"/api/v1/shipments/{ship_id}/proof-of-delivery/",
        {
            "recipient_name": "Dr. Jordan Taylor",
            "recipient_title": "Head Receiving Pharmacist",
            "package_intact": True,
            "temperature_verified": True,
            "notes": "Cold pack sealed",
        },
        format="json",
    )
    assert pod.status_code == status.HTTP_201_CREATED
    assert len(pod.data["data"]["signature_hash"]) == 64

    ship_check = client.get(f"/api/v1/shipments/{ship_id}/")
    assert ship_check.data["status"] == ShipmentStatus.DELIVERED
    so_check = client.get(f"/api/v1/sales-orders/{so_id}/")
    assert so_check.data["status"] == SalesOrderStatus.DELIVERED

    dup = client.post(
        f"/api/v1/shipments/{ship_id}/proof-of-delivery/",
        {"recipient_name": "Repeat Sign"},
        format="json",
    )
    assert dup.status_code == status.HTTP_409_CONFLICT
