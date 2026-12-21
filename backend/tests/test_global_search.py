"""Tests for Task 092 role-aware global search API."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.billing.models import Invoice
from apps.inventory.models import Warehouse
from apps.orders.models import PharmacyCustomer, SalesOrder
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_global_search_matches_entities_and_respects_rbac_visibility():
    admin = User.objects.create_user(
        email="admin092@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Admin",
        last_name="Root",
        role=RoleChoices.SUPER_ADMIN,
        is_active=True,
    )
    supplier_user = User.objects.create_user(
        email="supplier092@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Supplier",
        last_name="User",
        role=RoleChoices.SUPPLIER,
        is_active=True,
    )

    cat = MedicineCategory.objects.create(code="CAT-092", name="Vaccines")
    mfg = Manufacturer.objects.create(name="Nordic Bio 092", country="Denmark")
    form = DosageForm.objects.create(name="Vial 092", route_of_administration="injection")
    Medicine.objects.create(
        sku="AURORA-MED-092",
        brand_name="AuroraVax",
        generic_name="Vaccine-A",
        category=cat,
        manufacturer=mfg,
        dosage_form=form,
        strength="0.5mL",
        unit_price=Decimal("45.00"),
    )

    wh = Warehouse.objects.create(
        code="WH-AURORA-092",
        name="Aurora Distribution Hub",
        city="Boston",
        state="MA",
        country="USA",
    )
    cust = PharmacyCustomer.objects.create(
        code="CUST-092",
        name="Aurora Clinic Pharmacy",
        pharmacy_license="LIC-092",
        email="clinic092@pharmatrack.test",
    )
    so = SalesOrder.objects.create(order_number="SO-AURORA-092", customer=cust, warehouse=wh)
    Invoice.objects.create(
        invoice_number="INV-AURORA-092",
        sales_order=so,
        customer=cust,
        issue_date=date.today(),
        due_date=date.today() + timedelta(days=30),
        total_amount=Decimal("450.00"),
    )

    client = APIClient()
    client.force_authenticate(user=admin)
    admin_res = client.get("/api/v1/search/?q=Aurora")
    assert admin_res.status_code == status.HTTP_200_OK
    types_admin = {item["entity_type"] for item in admin_res.data["data"]["results"]}
    assert "medicine" in types_admin
    assert "sales_order" in types_admin
    assert "invoice" in types_admin

    # Supplier can discover medicine SKU/brand but cannot view customer orders or invoices
    client.force_authenticate(user=supplier_user)
    sup_res = client.get("/api/v1/search/?q=Aurora")
    assert sup_res.status_code == status.HTTP_200_OK
    types_sup = {item["entity_type"] for item in sup_res.data["data"]["results"]}
    assert "medicine" in types_sup
    assert "sales_order" not in types_sup
    assert "invoice" not in types_sup
