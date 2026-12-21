"""Tests for Task 073 configurable tax rules and invoice tax calculations."""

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
def test_configurable_tax_rule_creation_and_application():
    finance = User.objects.create_user(
        email="fin073@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fin",
        last_name="Manager",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    pharmacist = User.objects.create_user(
        email="pharm073@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="TAXCAT073", name="General")
    manufacturer = Manufacturer.objects.create(code="MFG073", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB073", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-073-1",
        brand_name="TaxMed 073",
        generic_name="Loratadine",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="10mg",
        unit_price="20.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-073",
        name="Tax WH 073",
        city="Boston",
        state="MA",
        country="USA",
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-073",
        name="Beacon Care 073",
        pharmacy_license="LIC-073",
        email="ap@beacon073.test",
        is_verified=True,
    )

    today = date.today()
    register_batch(
        batch_number="BAT-073-A",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=200),
        initial_quantity=50,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=finance)
    tax = client.post(
        "/api/v1/tax-rules/",
        {"code": "ma-pharma-tax", "name": "MA Wholesale Tax", "rate_percentage": "6.25"},
        format="json",
    )
    assert tax.status_code == status.HTTP_201_CREATED
    assert tax.data["code"] == "MA-PHARMA-TAX"

    client.force_authenticate(user=pharmacist)
    so = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-073-01",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 10}],
        },
        format="json",
    )
    so_id = so.data["id"]
    client.post(f"/api/v1/sales-orders/{so_id}/approve/")

    client.force_authenticate(user=finance)
    inv = client.post(
        "/api/v1/invoices/from-order/",
        {"sales_order": so_id, "tax_rule": tax.data["id"]},
        format="json",
    )
    assert inv.status_code == status.HTTP_201_CREATED
    # $200 subtotal * 6.25% = $12.50 tax -> $212.50 total
    assert inv.data["tax_amount"] == "12.50"
    assert inv.data["total_amount"] == "212.50"
    assert inv.data["tax_rule_code"] == "MA-PHARMA-TAX"
