"""Tests for Task 058 supplier payment tracking and overpayment protection."""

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
def test_supplier_payment_installments_and_overpayment_guard():
    finance = User.objects.create_user(
        email="fin058@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Finance",
        last_name="Manager",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    supplier_user = User.objects.create_user(
        email="sup058@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Sup",
        last_name="User",
        role=RoleChoices.SUPPLIER,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="PAYCAT058", name="General")
    manufacturer = Manufacturer.objects.create(code="MFG058", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB058", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-058-1",
        brand_name="GenMed 058",
        generic_name="Paracetamol",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="5.00",
        reorder_level=20,
    )
    warehouse = Warehouse.objects.create(
        code="WH-058",
        name="Pay WH 058",
        city="Miami",
        state="FL",
        country="USA",
    )
    supplier = Supplier.objects.create(
        code="SUP-058",
        name="PayVendorRx",
        license_number="LIC-058",
        email="ap@payvendor058.test",
        is_approved=True,
    )

    client = APIClient()
    client.force_authenticate(user=finance)
    po_resp = client.post(
        "/api/v1/purchase-orders/",
        {
            "po_number": "PO-058-01",
            "supplier": str(supplier.id),
            "warehouse": str(warehouse.id),
            "items": [
                {"medicine": str(medicine.id), "quantity_ordered": 100, "unit_cost": "10.00"}
            ],
        },
        format="json",
    )
    po_id = po_resp.data["id"]

    # Draft PO cannot accept payment yet
    draft_pay = client.post(
        "/api/v1/supplier-payments/",
        {"payment_reference": "PAY-058-BAD", "purchase_order": po_id, "amount": "500.00"},
        format="json",
    )
    assert draft_pay.status_code == status.HTTP_409_CONFLICT

    client.post(f"/api/v1/purchase-orders/{po_id}/approve/")

    # Partial payment $600 of $1000 succeeds
    p1 = client.post(
        "/api/v1/supplier-payments/",
        {
            "payment_reference": "pay-058-01",
            "purchase_order": po_id,
            "amount": "600.00",
            "payment_method": "ach",
        },
        format="json",
    )
    assert p1.status_code == status.HTTP_201_CREATED
    assert p1.data["payment_reference"] == "PAY-058-01"
    assert p1.data["supplier_code"] == "SUP-058"

    # Overpayment ($500 when $400 left) rejected with 409
    over = client.post(
        "/api/v1/supplier-payments/",
        {"payment_reference": "PAY-058-OVER", "purchase_order": po_id, "amount": "500.00"},
        format="json",
    )
    assert over.status_code == status.HTTP_409_CONFLICT

    # Non-finance/supplier role cannot record disbursement
    client.force_authenticate(user=supplier_user)
    unauth = client.post(
        "/api/v1/supplier-payments/",
        {"payment_reference": "PAY-058-UNAUTH", "purchase_order": po_id, "amount": "400.00"},
        format="json",
    )
    assert unauth.status_code == status.HTTP_403_FORBIDDEN
