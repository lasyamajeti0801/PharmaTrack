"""Tests for Task 062 sales order creation and customer verification checks."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import Warehouse
from apps.orders.models import PharmacyCustomer, SalesOrderStatus
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_sales_order_creation_validates_customer_and_computes_totals():
    pharmacist = User.objects.create_user(
        email="pharm062@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="SOCAT062", name="Pain Relief")
    manufacturer = Manufacturer.objects.create(code="MFG062", name="CareMfg")
    dosage = DosageForm.objects.create(code="TAB062", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-062-1",
        brand_name="ReliefTab 062",
        generic_name="Acetaminophen",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="11.50",
        reorder_level=20,
    )
    warehouse = Warehouse.objects.create(
        code="WH-062",
        name="Dispatch WH 062",
        city="Atlanta",
        state="GA",
        country="USA",
    )
    unverified = PharmacyCustomer.objects.create(
        code="CUST-062-BAD",
        name="Unverified Clinic",
        pharmacy_license="LIC-UNV-062",
        email="bad@clinic062.test",
        is_verified=False,
    )
    verified = PharmacyCustomer.objects.create(
        code="CUST-062-OK",
        name="Verified Hospital",
        pharmacy_license="LIC-VER-062",
        email="orders@hosp062.test",
        is_verified=True,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)

    bad_resp = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-BAD-062",
            "customer": str(unverified.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 10}],
        },
        format="json",
    )
    assert bad_resp.status_code == status.HTTP_400_BAD_REQUEST

    ok_resp = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "so-2026-062",
            "customer": str(verified.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 10}],
        },
        format="json",
    )
    assert ok_resp.status_code == status.HTTP_201_CREATED
    assert ok_resp.data["order_number"] == "SO-2026-062"
    assert ok_resp.data["status"] == SalesOrderStatus.DRAFT
    # Defaults unit_price from medicine.unit_price ($11.50 * 10 = $115.00)
    assert ok_resp.data["total_amount"] == "115.00"
