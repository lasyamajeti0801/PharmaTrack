"""Tests for Task 079 financial revenue analytics endpoint."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.billing.models import Invoice, InvoiceItem
from apps.billing.services import record_invoice_payment
from apps.orders.models import PharmacyCustomer
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_revenue_analytics_aggregates_billed_collected_and_top_medicines():
    finance = User.objects.create_user(
        email="fin079@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fin",
        last_name="Analyst",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="REVCAT079", name="General")
    manufacturer = Manufacturer.objects.create(code="MFG079", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB079", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-079-1",
        brand_name="RevMed 079",
        generic_name="Atorvastatin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="20mg",
        unit_price="30.00",
        reorder_level=10,
    )
    customer = PharmacyCustomer.objects.create(
        code="CUST-079",
        name="Beacon Care 079",
        pharmacy_license="LIC-079",
        email="ap@beacon079.test",
        is_verified=True,
    )

    today = date.today()
    invoice = Invoice.objects.create(
        invoice_number="INV-079-01",
        customer=customer,
        issue_date=today,
        due_date=today + timedelta(days=30),
        tax_amount=Decimal("20.00"),
    )
    InvoiceItem.objects.create(
        invoice=invoice,
        medicine=medicine,
        description="RevMed 079",
        quantity=10,
        unit_price=Decimal("30.00"),
    )
    invoice.recalculate_totals()
    record_invoice_payment(
        transaction_reference="TXN-079-01",
        invoice=invoice,
        amount=Decimal("160.00"),
        performed_by=finance,
    )

    client = APIClient()
    client.force_authenticate(user=finance)
    resp = client.get("/api/v1/invoices/revenue-analytics/")
    assert resp.status_code == status.HTTP_200_OK
    kpis = resp.data["data"]
    assert kpis["gross_billed"] == "320.00"
    assert kpis["collected_revenue"] == "160.00"
    assert kpis["collection_rate_pct"] == 50.0
    assert kpis["top_medicines"][0]["sku"] == "MED-079-1"
    assert len(kpis["monthly_trend"]) == 1
