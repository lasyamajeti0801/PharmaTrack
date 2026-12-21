"""Tests for Task 056 purchase order approval and dispatch workflows."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import Warehouse
from apps.procurement.models import PurchaseOrderStatus, Supplier
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_purchase_order_high_value_requires_finance_approval():
    pharmacist = User.objects.create_user(
        email="pharm056@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    finance = User.objects.create_user(
        email="fin056@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Fin",
        last_name="Controller",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )
    wh_mgr = User.objects.create_user(
        email="wh056@pharmatrack.test",
        password="StrongPassword123!",
        first_name="WH",
        last_name="Manager",
        role=RoleChoices.WAREHOUSE_MANAGER,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="ONC056", name="Oncology")
    manufacturer = Manufacturer.objects.create(code="MFG056", name="BioGen")
    dosage = DosageForm.objects.create(code="VIAL056", name="Vial")
    medicine = Medicine.objects.create(
        sku="MED-056-1",
        brand_name="OncoShield 056",
        generic_name="Rituximab",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="300.00",
        reorder_level=5,
    )
    warehouse = Warehouse.objects.create(
        code="WH-056",
        name="Central Vault 056",
        city="Boston",
        state="MA",
        country="USA",
    )
    supplier = Supplier.objects.create(
        code="SUP-056",
        name="BioDirect",
        license_number="LIC-056",
        email="orders@biodirect056.test",
        is_approved=True,
    )

    client = APIClient()
    client.force_authenticate(user=wh_mgr)
    po_resp = client.post(
        "/api/v1/purchase-orders/",
        {
            "po_number": "PO-HV-056",
            "supplier": str(supplier.id),
            "warehouse": str(warehouse.id),
            "items": [
                {"medicine": str(medicine.id), "quantity_ordered": 30, "unit_cost": "250.00"}
            ],
        },
        format="json",
    )
    assert po_resp.status_code == status.HTTP_201_CREATED
    po_id = po_resp.data["id"]

    # Submit PO ($7,500 >= $5,000 threshold)
    sub = client.post(f"/api/v1/purchase-orders/{po_id}/submit/")
    assert sub.status_code == status.HTTP_200_OK
    assert sub.data["data"]["status"] == PurchaseOrderStatus.PENDING_APPROVAL

    # Warehouse Manager cannot approve
    wh_app = client.post(f"/api/v1/purchase-orders/{po_id}/approve/")
    assert wh_app.status_code == status.HTTP_403_FORBIDDEN

    # Pharmacist blocked by $5,000 Finance threshold rule
    client.force_authenticate(user=pharmacist)
    pharm_app = client.post(f"/api/v1/purchase-orders/{po_id}/approve/")
    assert pharm_app.status_code == status.HTTP_403_FORBIDDEN

    # Finance Manager approves and dispatches
    client.force_authenticate(user=finance)
    app = client.post(f"/api/v1/purchase-orders/{po_id}/approve/")
    assert app.status_code == status.HTTP_200_OK
    assert app.data["data"]["status"] == PurchaseOrderStatus.APPROVED

    disp = client.post(f"/api/v1/purchase-orders/{po_id}/dispatch/")
    assert disp.status_code == status.HTTP_200_OK
    assert disp.data["data"]["status"] == PurchaseOrderStatus.ORDERED
