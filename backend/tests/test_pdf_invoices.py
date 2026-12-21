"""Tests for Task 078 PDF invoice download generation."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.billing.models import Invoice, InvoiceItem
from apps.orders.models import PharmacyCustomer
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_download_invoice_pdf_returns_valid_pdf_document():
    finance = User.objects.create_user(
        email="fin078@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fin",
        last_name="Manager",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="PDFCAT078", name="General")
    manufacturer = Manufacturer.objects.create(code="MFG078", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB078", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-078-1",
        brand_name="CareMed 078",
        generic_name="Amoxicillin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="15.00",
        reorder_level=10,
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-078",
        name="Beacon Care 078",
        pharmacy_license="LIC-078",
        email="ap@beacon078.test",
        is_verified=True,
    )

    today = date.today()
    invoice = Invoice.objects.create(
        invoice_number="INV-078-PDF",
        customer=customer,
        issue_date=today,
        due_date=today + timedelta(days=30),
    )
    InvoiceItem.objects.create(
        invoice=invoice,
        medicine=medicine,
        description="CareMed 078 500mg",
        quantity=10,
        unit_price=Decimal("15.00"),
    )
    invoice.recalculate_totals()

    client = APIClient()
    client.force_authenticate(user=finance)
    resp = client.get(f"/api/v1/invoices/{invoice.id}/download-pdf/")
    assert resp.status_code == status.HTTP_200_OK
    assert resp["Content-Type"] == "application/pdf"
    assert 'filename="INV-078-PDF.pdf"' in resp["Content-Disposition"]
    assert resp.content.startswith(b"%PDF-1.")
    assert len(resp.content) > 500
