"""Tests for Task 070 distribution analytics aggregation endpoint."""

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
def test_distribution_analytics_aggregates_orders_shipments_and_pod():
    pharmacist = User.objects.create_user(
        email="pharm070@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="DIST070", name="General")
    manufacturer = Manufacturer.objects.create(code="MFG070", name="CareCo")
    dosage = DosageForm.objects.create(code="TAB070", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-070-1",
        brand_name="CareTab 070",
        generic_name="Amoxicillin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="20.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-070",
        name="Central Hub 070",
        city="Boston",
        state="MA",
        country="USA",
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-070",
        name="BayState Pharmacy",
        pharmacy_license="LIC-070",
        email="orders@baystate070.test",
        is_verified=True,
    )

    today = date.today()
    register_batch(
        batch_number="BAT-070-A",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=200),
        initial_quantity=50,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)
    so = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-070-01",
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
        {
            "shipment_number": "SHP-070-01",
            "sales_order": so_id,
            "carrier_name": "MedExpress",
            "estimated_arrival": (today + timedelta(days=2)).isoformat(),
        },
        format="json",
    )
    ship_id = ship.data["id"]
    client.post(
        f"/api/v1/shipments/{ship_id}/proof-of-delivery/",
        {"recipient_name": "Alex Morgan"},
        format="json",
    )

    analytics = client.get("/api/v1/sales-orders/analytics/")
    assert analytics.status_code == status.HTTP_200_OK
    kpis = analytics.data["data"]
    assert kpis["total_orders"] == 1
    assert kpis["total_order_value"] == "200.00"
    assert kpis["delivered_shipments"] == 1
    assert kpis["on_time_delivery_rate_pct"] == 100.0
