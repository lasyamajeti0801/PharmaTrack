"""Tests for Task 059 supplier performance analytics endpoints."""

from datetime import date, timedelta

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
def test_supplier_performance_scorecard_and_analytics():
    pharmacist = User.objects.create_user(
        email="pharm059@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    finance = User.objects.create_user(
        email="fin059@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fin",
        last_name="Manager",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="ANACAT059", name="Vaccines")
    manufacturer = Manufacturer.objects.create(code="MFG059", name="VaxLabs")
    dosage = DosageForm.objects.create(code="VIAL059", name="Vial")
    medicine = Medicine.objects.create(
        sku="MED-059-1",
        brand_name="VaxGuard 059",
        generic_name="Vaccine",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="0.5mL",
        unit_price="50.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-059",
        name="Cold Vault 059",
        city="Denver",
        state="CO",
        country="USA",
    )
    supplier = Supplier.objects.create(
        code="SUP-059",
        name="VaxSupply Co",
        license_number="LIC-059",
        email="perf@vaxsupply059.test",
        is_approved=True,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)
    po_resp = client.post(
        "/api/v1/purchase-orders/",
        {
            "po_number": "PO-059-01",
            "supplier": str(supplier.id),
            "warehouse": str(warehouse.id),
            "expected_delivery_date": (date.today() + timedelta(days=5)).isoformat(),
            "items": [
                {"medicine": str(medicine.id), "quantity_ordered": 50, "unit_cost": "20.00"}
            ],
        },
        format="json",
    )
    po_id = po_resp.data["id"]
    po_item_id = po_resp.data["items"][0]["id"]
    client.post(f"/api/v1/purchase-orders/{po_id}/approve/")

    today = date.today()
    client.post(
        "/api/v1/goods-receipts/",
        {
            "receipt_number": "GRN-059-01",
            "purchase_order": po_id,
            "items": [
                {
                    "po_item": po_item_id,
                    "quantity_received": 40,
                    "batch_number": "BAT-059-01",
                    "manufacturing_date": (today - timedelta(days=10)).isoformat(),
                    "expiry_date": (today + timedelta(days=200)).isoformat(),
                }
            ],
        },
        format="json",
    )

    client.force_authenticate(user=finance)
    client.post(
        "/api/v1/supplier-payments/",
        {"payment_reference": "PAY-059-01", "purchase_order": po_id, "amount": "700.00"},
        format="json",
    )

    perf = client.get(f"/api/v1/suppliers/{supplier.id}/performance/")
    assert perf.status_code == status.HTTP_200_OK
    metrics = perf.data["data"]
    assert metrics["total_orders"] == 1
    assert metrics["total_spend"] == "1000.00"
    assert metrics["total_paid"] == "700.00"
    assert metrics["outstanding_balance"] == "300.00"
    assert metrics["fulfillment_rate_pct"] == 80.0
    assert metrics["on_time_delivery_rate_pct"] == 100.0

    board = client.get("/api/v1/suppliers/analytics/")
    assert board.status_code == status.HTTP_200_OK
    assert board.data["data"]["count"] >= 1
