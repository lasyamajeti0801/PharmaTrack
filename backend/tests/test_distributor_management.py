"""Tests for Task 067 distributor management and cold-chain assignment enforcement."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.services import register_batch
from apps.inventory.models import Warehouse
from apps.orders.models import PharmacyCustomer
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_distributor_cold_chain_assignment_guard():
    wh_mgr = User.objects.create_user(
        email="wh067@pharmatrack.test",
        password="StrongPassword123!",
        first_name="WH",
        last_name="Manager",
        role=RoleChoices.WAREHOUSE_MANAGER,
        is_active=True,
    )
    pharmacist = User.objects.create_user(
        email="pharm067@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="DISTCAT067", name="Biologics")
    manufacturer = Manufacturer.objects.create(code="MFG067", name="CryoLabs")
    dosage = DosageForm.objects.create(code="VIAL067", name="Vial")
    medicine = Medicine.objects.create(
        sku="MED-067-1",
        brand_name="CryoBio 067",
        generic_name="Insulin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="100U/mL",
        unit_price="45.00",
        cold_chain_required=True,
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-067",
        name="Cold Hub 067",
        city="Boston",
        state="MA",
        country="USA",
        supports_cold_chain=True,
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-067",
        name="Harbor Hospital 067",
        pharmacy_license="LIC-067",
        email="rx@harbor067.test",
        is_verified=True,
    )

    today = date.today()
    register_batch(
        batch_number="BAT-067-A",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=180),
        initial_quantity=20,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=wh_mgr)

    ambient_dist = client.post(
        "/api/v1/distributors/",
        {
            "code": "dist-amb-067",
            "name": "Standard Freight",
            "license_number": "DOT-AMB-067",
            "email": "ops@standard067.test",
            "supports_cold_chain": False,
        },
        format="json",
    )
    assert ambient_dist.status_code == status.HTTP_201_CREATED

    cold_dist = client.post(
        "/api/v1/distributors/",
        {
            "code": "dist-cold-067",
            "name": "CryoFleet Express",
            "license_number": "DOT-COLD-067",
            "email": "ops@cryofleet067.test",
            "supports_cold_chain": True,
            "fleet_size": 12,
        },
        format="json",
    )
    assert cold_dist.status_code == status.HTTP_201_CREATED

    client.force_authenticate(user=pharmacist)
    so = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-067-01",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 10}],
        },
        format="json",
    )
    so_id = so.data["id"]
    client.post(f"/api/v1/sales-orders/{so_id}/approve/")

    ship = client.post(
        "/api/v1/shipments/",
        {"shipment_number": "SHP-067-01", "sales_order": so_id, "carrier_name": "TempFleet"},
        format="json",
    )
    ship_id = ship.data["id"]

    # Reject non-cold-chain distributor for cold-chain shipment
    bad_assign = client.post(
        f"/api/v1/shipments/{ship_id}/assign-distributor/",
        {"distributor": ambient_dist.data["id"]},
        format="json",
    )
    assert bad_assign.status_code == status.HTTP_409_CONFLICT

    ok_assign = client.post(
        f"/api/v1/shipments/{ship_id}/assign-distributor/",
        {"distributor": cold_dist.data["id"]},
        format="json",
    )
    assert ok_assign.status_code == status.HTTP_200_OK
    assert ok_assign.data["data"]["distributor_code"] == "DIST-COLD-067"
