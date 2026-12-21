"""Tests for Task 063 sales order validation (credit limit, expiry stock, approval)."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.services import register_batch
from apps.inventory.models import Warehouse
from apps.orders.models import PharmacyCustomer, SalesOrderStatus
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_sales_order_approval_checks_credit_limit_and_valid_batch_stock():
    pharmacist = User.objects.create_user(
        email="pharm063@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="APPCAT063", name="Antibiotics")
    manufacturer = Manufacturer.objects.create(code="MFG063", name="BioMed")
    dosage = DosageForm.objects.create(code="CAP063", name="Capsule")
    medicine = Medicine.objects.create(
        sku="MED-063-1",
        brand_name="AmoxiCare 063",
        generic_name="Amoxicillin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="50.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-063",
        name="East Depot 063",
        city="Newark",
        state="NJ",
        country="USA",
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-063",
        name="City Health Pharmacy",
        pharmacy_license="LIC-063",
        email="ap@cityhealth063.test",
        credit_limit="1000.00",
        is_verified=True,
    )

    today = date.today()
    register_batch(
        batch_number="BAT-063-A",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=30),
        expiry_date=today + timedelta(days=180),
        initial_quantity=30,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)

    # Order exceeding credit limit ($50 * 25 = $1250 > $1000) is blocked on approval
    over_credit = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-063-CREDIT",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 25}],
        },
        format="json",
    )
    app_bad = client.post(f"/api/v1/sales-orders/{over_credit.data['id']}/approve/")
    assert app_bad.status_code == status.HTTP_409_CONFLICT
    assert app_bad.data["error"]["code"] == "credit_limit_exceeded"

    # Valid order ($50 * 15 = $750 <= $1000 credit and <= 30 batch stock) approves cleanly
    valid = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-063-OK",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 15}],
        },
        format="json",
    )
    oid = valid.data["id"]
    assert client.post(f"/api/v1/sales-orders/{oid}/submit/").status_code == status.HTTP_200_OK
    app_ok = client.post(f"/api/v1/sales-orders/{oid}/approve/")
    assert app_ok.status_code == status.HTTP_200_OK
    assert app_ok.data["data"]["status"] == SalesOrderStatus.APPROVED
