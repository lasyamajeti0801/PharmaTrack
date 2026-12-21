"""Tests for Task 075 customer payment transaction recording and settlement."""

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
def test_record_partial_and_final_invoice_payments():
    finance = User.objects.create_user(
        email="fin075@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fin",
        last_name="Controller",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    pharmacist = User.objects.create_user(
        email="pharm075@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="PAYCAT075", name="General")
    manufacturer = Manufacturer.objects.create(code="MFG075", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB075", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-075-1",
        brand_name="CareMed 075",
        generic_name="Amoxicillin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="40.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-075",
        name="Pay WH 075",
        city="Boston",
        state="MA",
        country="USA",
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-075",
        name="Beacon Care 075",
        pharmacy_license="LIC-075",
        email="ap@beacon075.test",
        is_verified=True,
    )

    today = date.today()
    register_batch(
        batch_number="BAT-075-A",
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
            "order_number": "SO-075-01",
            "customer": str(customer.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 10}],
        },
        format="json",
    )
    so_id = so.data["id"]
    client.post(f"/api/v1/sales-orders/{so_id}/approve/")

    client.force_authenticate(user=finance)
    inv = client.post("/api/v1/invoices/from-order/", {"sales_order": so_id}, format="json")
    inv_id = inv.data["id"]  # Total = $400.00

    # Partial payment $150 -> status PARTIALLY_PAID
    p1 = client.post(
        f"/api/v1/invoices/{inv_id}/record-payment/",
        {"transaction_reference": "txn-075-01", "amount": "150.00", "payment_method": "ach"},
        format="json",
    )
    assert p1.status_code == status.HTTP_201_CREATED
    assert p1.data["data"]["transaction_reference"] == "TXN-075-01"

    inv_mid = client.get(f"/api/v1/invoices/{inv_id}/")
    assert inv_mid.data["status"] == InvoiceStatus.PARTIALLY_PAID
    assert inv_mid.data["balance_due"] == "250.00"

    # Overpayment rejected ($300 > $250 remaining)
    over = client.post(
        "/api/v1/payments/",
        {"transaction_reference": "TXN-075-OVER", "invoice": inv_id, "amount": "300.00"},
        format="json",
    )
    assert over.status_code == status.HTTP_409_CONFLICT

    # Remaining $250 -> PAID
    p2 = client.post(
        "/api/v1/payments/",
        {"transaction_reference": "TXN-075-02", "invoice": inv_id, "amount": "250.00"},
        format="json",
    )
    assert p2.status_code == status.HTTP_201_CREATED

    inv_done = client.get(f"/api/v1/invoices/{inv_id}/")
    assert inv_done.data["status"] == InvoiceStatus.PAID
    assert inv_done.data["balance_due"] == "0.00"

    # Voiding a paid invoice blocked with 409
    void_resp = client.post(f"/api/v1/invoices/{inv_id}/void/")
    assert void_resp.status_code == status.HTTP_409_CONFLICT
