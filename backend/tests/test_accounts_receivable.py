"""Tests for Task 076 accounts receivable aging buckets and overdue flagging."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.billing.models import Invoice, InvoiceItem, InvoiceStatus
from apps.notifications.models import Notification
from apps.orders.models import PharmacyCustomer
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_accounts_receivable_aging_buckets_and_overdue_flagging():
    finance = User.objects.create_user(
        email="fin076@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fin",
        last_name="Manager",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="ARCAT076", name="General")
    manufacturer = Manufacturer.objects.create(code="MFG076", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB076", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-076-1",
        brand_name="CareMed 076",
        generic_name="Aspirin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="100mg",
        unit_price="10.00",
        reorder_level=10,
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-076",
        name="Beacon Care 076",
        pharmacy_license="LIC-076",
        email="ap@beacon076.test",
        is_verified=True,
    )

    today = date.today()
    inv_current = Invoice.objects.create(
        invoice_number="INV-076-CUR",
        customer=customer,
        issue_date=today,
        due_date=today + timedelta(days=15),
    )
    InvoiceItem.objects.create(
        invoice=inv_current,
        medicine=medicine,
        description="Line 1",
        quantity=10,
        unit_price=Decimal("20.00"),
    )
    inv_current.recalculate_totals()

    inv_old = Invoice.objects.create(
        invoice_number="INV-076-OLD",
        customer=customer,
        issue_date=today - timedelta(days=60),
        due_date=today - timedelta(days=20),
    )
    InvoiceItem.objects.create(
        invoice=inv_old,
        medicine=medicine,
        description="Line 2",
        quantity=15,
        unit_price=Decimal("20.00"),
    )
    inv_old.recalculate_totals()

    client = APIClient()
    client.force_authenticate(user=finance)

    flag_resp = client.post("/api/v1/invoices/flag-overdue/")
    assert flag_resp.status_code == status.HTTP_200_OK
    assert flag_resp.data["data"]["flagged_count"] == 1
    assert flag_resp.data["data"]["invoice_numbers"] == ["INV-076-OLD"]
    inv_old.refresh_from_db()
    assert inv_old.status == InvoiceStatus.OVERDUE
    assert Notification.objects.filter(reference_key=f"overdue-invoice:{inv_old.id}").exists()

    ar_resp = client.get("/api/v1/invoices/receivables/")
    assert ar_resp.status_code == status.HTTP_200_OK
    ar = ar_resp.data["data"]
    assert ar["total_receivable"] == "500.00"
    assert ar["overdue_receivable"] == "300.00"
    assert ar["aging_buckets"]["current"] == "200.00"
    assert ar["aging_buckets"]["1_30_days"] == "300.00"
    assert ar["customers"][0]["customer_code"] == "CUST-076"
