"""Tests for Task 077 supplier payable tracking and settlement."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import Warehouse
from apps.procurement.models import PurchaseOrder, Supplier
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_supplier_payables_aging_and_settlement():
    finance = User.objects.create_user(
        email="fin077@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fin",
        last_name="Controller",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="APCAT077", name="General")
    manufacturer = Manufacturer.objects.create(code="MFG077", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB077", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-077-1",
        brand_name="CareMed 077",
        generic_name="Amoxicillin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="12.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-077",
        name="AP WH 077",
        city="Boston",
        state="MA",
        country="USA",
    )
    supplier = Supplier.objects.create(
        code="SUP-077",
        name="NorthStar Pharma",
        license_number="LIC-077",
        email="ap@northstar077.test",
        payment_terms_days=15,
        is_approved=True,
    )

    client = APIClient()
    client.force_authenticate(user=finance)
    po = client.post(
        "/api/v1/purchase-orders/",
        {
            "po_number": "PO-077-01",
            "supplier": str(supplier.id),
            "warehouse": str(warehouse.id),
            "items": [
                {"medicine": str(medicine.id), "quantity_ordered": 100, "unit_cost": "8.00"}
            ],
        },
        format="json",
    )
    po_id = po.data["id"]
    client.post(f"/api/v1/purchase-orders/{po_id}/approve/")
    # Simulate approval 30 days ago so payment terms (15d) are overdue
    PurchaseOrder.objects.filter(pk=po_id).update(
        approved_at=timezone.now() - timedelta(days=30)
    )

    ap_list = client.get("/api/v1/payables/")
    assert ap_list.status_code == status.HTTP_200_OK
    ap = ap_list.data["data"]
    assert ap["total_payable"] == "800.00"
    assert ap["overdue_payable"] == "800.00"
    assert ap["payables"][0]["is_overdue"] is True

    settle = client.post(
        "/api/v1/payables/settle/",
        {
            "payment_reference": "ap-settle-077",
            "purchase_order": po_id,
            "amount": "800.00",
            "payment_method": "wire_transfer",
        },
        format="json",
    )
    assert settle.status_code == status.HTTP_201_CREATED

    ap_after = client.get("/api/v1/payables/")
    assert ap_after.data["data"]["total_payable"] == "0.00"
    assert ap_after.data["data"]["open_po_count"] == 0
