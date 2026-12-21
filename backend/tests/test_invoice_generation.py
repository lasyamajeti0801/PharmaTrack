"""Tests for Task 072 automated invoice generation from sales orders."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.services import register_batch
from apps.billing.models import InvoiceStatus
from apps.inventory.models import Warehouse
from apps.orders.models import PharmacyCustomer
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_generate_invoice_from_order_prevents_duplicates_and_calculates_due_date():
    finance = User.objects.create_user(
        email="fin072@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fin",
        last_name="Manager",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    pharmacist = User.objects.create_user(
        email="pharm072@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="INVCAT072", name="General")
    manufacturer = Manufacturer.objects.create(code="MFG072", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB072", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-072-1",
        brand_name="MedCare 072",
        generic_name="Amoxicillin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="25.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-072",
        name="Bill WH 072",
        city="Boston",
        state="MA",
        country="USA",
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-072",
        name="City Pharmacy 072",
        pharmacy_license="LIC-072",
        email="ap@city072.test",
        payment_terms_days=45,
        is_verified=True,
    )

    today = date.today()
    register_batch(
        batch_number="BAT-072-A",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=15),
        expiry_date=today + timedelta(days=200),
        initial_quantity=40,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)
    so = client.post(
        "/api/v1/sales-orders/",
        {
            "order_number": "SO-072-01",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 12}],
        },
        format="json",
    )
    so_id = so.data["id"]

    # Draft order cannot generate invoice yet
    client.force_authenticate(user=finance)
    draft_inv = client.post(
        "/api/v1/invoices/from-order/",
        {"sales_order": so_id},
        format="json",
    )
    assert draft_inv.status_code == status.HTTP_409_CONFLICT

    client.force_authenticate(user=pharmacist)
    client.post(f"/api/v1/sales-orders/{so_id}/approve/")

    client.force_authenticate(user=finance)
    inv = client.post(
        "/api/v1/invoices/from-order/",
        {"sales_order": so_id},
        format="json",
    )
    assert inv.status_code == status.HTTP_201_CREATED
    assert inv.data["invoice_number"] == "INV-SO-072-01"
    assert inv.data["total_amount"] == "300.00"
    assert inv.data["due_date"] == (today + timedelta(days=45)).isoformat()
    assert inv.data["status"] == InvoiceStatus.ISSUED

    # Duplicate invoice for same order blocked with 409
    dup = client.post("/api/v1/invoices/from-order/", {"sales_order": so_id}, format="json")
    assert dup.status_code == status.HTTP_409_CONFLICT

    # Void unpaid invoice succeeds
    void_resp = client.post(f"/api/v1/invoices/{inv.data['id']}/void/", {"reason": "Reissue"})
    assert void_resp.status_code == status.HTTP_200_OK
    assert void_resp.data["data"]["status"] == InvoiceStatus.VOID
