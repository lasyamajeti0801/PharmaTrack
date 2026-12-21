"""Tests for Task 074 discount management and tax-recalculation integration."""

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
def test_discount_rule_minimum_threshold_cap_and_tax_recomputation():
    finance = User.objects.create_user(
        email="fin074@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fin",
        last_name="Manager",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    pharmacist = User.objects.create_user(
        email="pharm074@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="DSCCAT074", name="General")
    manufacturer = Manufacturer.objects.create(code="MFG074", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB074", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-074-1",
        brand_name="CareMed 074",
        generic_name="Ibuprofen",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="400mg",
        unit_price="50.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-074",
        name="Disc WH 074",
        city="Boston",
        state="MA",
        country="USA",
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-074",
        name="Beacon Care 074",
        pharmacy_license="LIC-074",
        email="ap@beacon074.test",
        is_verified=True,
    )

    today = date.today()
    register_batch(
        batch_number="BAT-074-A",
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
        {"code": "TAX-074", "name": "10% Tax", "rate_percentage": "10.00"},
        format="json",
    )
    high_min = client.post(
        "/api/v1/discounts/",
        {
            "code": "BULK-HIGH",
            "name": "Enterprise Tier",
            "discount_type": "percentage",
            "value": "15.00",
            "minimum_order_amount": "5000.00",
        },
        format="json",
    )
    valid_disc = client.post(
        "/api/v1/discounts/",
        {
            "code": "bulk-10",
            "name": "10% Wholesale Discount (capped at $40)",
            "discount_type": "percentage",
            "value": "10.00",
            "minimum_order_amount": "200.00",
            "max_discount_amount": "40.00",
            "valid_from": (today - timedelta(days=1)).isoformat(),
            "valid_until": (today + timedelta(days=30)).isoformat(),
        },
        format="json",
    )
    assert valid_disc.status_code == status.HTTP_201_CREATED
    assert valid_disc.data["code"] == "BULK-10"

    client.force_authenticate(user=pharmacist)
    so = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-074-01",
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
    inv_id = inv.data["id"]

    # Reject discount failing minimum threshold
    fail_min = client.post(
        f"/api/v1/invoices/{inv_id}/apply-discount/",
        {"discount_rule": high_min.data["id"]},
        format="json",
    )
    assert fail_min.status_code == status.HTTP_409_CONFLICT

    # Subtotal = $500; 10% = $50 capped at $40 -> taxable $460 * 10% = $46 tax -> $506 total
    applied = client.post(
        f"/api/v1/invoices/{inv_id}/apply-discount/",
        {"discount_rule": valid_disc.data["id"]},
        format="json",
    )
    assert applied.status_code == status.HTTP_200_OK
    updated = applied.data["data"]
    assert updated["discount_amount"] == "40.00"
    assert updated["tax_amount"] == "46.00"
    assert updated["total_amount"] == "506.00"
