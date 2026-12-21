"""Tests for Task 071 invoice database models and total recalculation."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.billing.models import Invoice, InvoiceItem, InvoiceStatus
from apps.orders.models import PharmacyCustomer
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory


@pytest.mark.django_db
def test_invoice_model_totals_balance_and_due_date_validation():
    category = MedicineCategory.objects.create(code="INV071", name="Cardiology")
    manufacturer = Manufacturer.objects.create(code="MFG071", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB071", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-071-1",
        brand_name="CardioTab 071",
        generic_name="Losartan",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="50mg",
        unit_price="15.00",
        reorder_level=10,
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-071",
        name="Beacon Pharmacy 071",
        pharmacy_license="LIC-071",
        email="ap@beacon071.test",
        is_verified=True,
    )

    today = date.today()
    with pytest.raises(ValidationError):
        Invoice.objects.create(
            invoice_number="INV-BAD-071",
            customer=customer,
            issue_date=today,
            due_date=today - timedelta(days=1),
        )

    invoice = Invoice.objects.create(
        invoice_number="INV-2026-071",
        customer=customer,
        issue_date=today,
        due_date=today + timedelta(days=30),
        discount_amount=Decimal("20.00"),
        tax_amount=Decimal("10.00"),
        status=InvoiceStatus.ISSUED,
    )
    InvoiceItem.objects.create(
        invoice=invoice,
        medicine=medicine,
        description="CardioTab 071 50mg",
        quantity=10,
        unit_price=Decimal("15.00"),
    )
    total = invoice.recalculate_totals()
    assert invoice.subtotal_amount == Decimal("150.00")
    assert total == Decimal("140.00")
    assert invoice.balance_due == Decimal("140.00")
