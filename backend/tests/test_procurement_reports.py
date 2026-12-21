"""Tests for Task 060 procurement reports and CSV export."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import Warehouse
from apps.procurement.models import Supplier
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_procurement_summary_report_and_csv_export():
    finance = User.objects.create_user(
        email="fin060@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fin",
        last_name="Analyst",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="RPT060", name="Cardiology")
    manufacturer = Manufacturer.objects.create(code="MFG060", name="MediCorp")
    dosage = DosageForm.objects.create(code="TAB060", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-060-1",
        brand_name="CardioFix 060",
        generic_name="Atenolol",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="50mg",
        unit_price="12.00",
        reorder_level=15,
    )
    warehouse = Warehouse.objects.create(
        code="WH-060",
        name="West Hub 060",
        city="Phoenix",
        state="AZ",
        country="USA",
    )
    supplier = Supplier.objects.create(
        code="SUP-060",
        name="DesertPharma",
        license_number="LIC-060",
        email="rpt@desert060.test",
        is_approved=True,
    )

    client = APIClient()
    client.force_authenticate(user=finance)
    po = client.post(
        "/api/v1/purchase-orders/",
        {
            "po_number": "PO-060-01",
            "supplier": str(supplier.id),
            "warehouse": str(warehouse.id),
            "items": [
                {"medicine": str(medicine.id), "quantity_ordered": 100, "unit_cost": "7.50"}
            ],
        },
        format="json",
    )
    po_id = po.data["id"]
    client.post(f"/api/v1/purchase-orders/{po_id}/approve/")
    client.post(
        "/api/v1/supplier-payments/",
        {"payment_reference": "PAY-060-01", "purchase_order": po_id, "amount": "250.00"},
        format="json",
    )

    rpt = client.get("/api/v1/purchase-orders/report/")
    assert rpt.status_code == status.HTTP_200_OK
    payload = rpt.data["data"]
    assert payload["total_orders"] == 1
    assert payload["total_spend"] == "750.00"
    assert payload["total_paid"] == "250.00"
    assert payload["outstanding_payables"] == "500.00"

    csv_resp = client.get("/api/v1/purchase-orders/export-csv/")
    assert csv_resp.status_code == status.HTTP_200_OK
    assert csv_resp["Content-Type"] == "text/csv"
    body = csv_resp.content.decode("utf-8")
    assert "PO-060-01" in body
    assert "500.00" in body
