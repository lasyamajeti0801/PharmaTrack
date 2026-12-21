"""Tests for Task 055 purchase order generation (direct and from requisition)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import Warehouse
from apps.procurement.models import RequisitionStatus, Supplier, SupplierMedicine
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_generate_purchase_order_from_approved_requisition():
    pharmacist = User.objects.create_user(
        email="pharm055@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="POCAT055", name="Endocrinology")
    manufacturer = Manufacturer.objects.create(code="MFG055", name="GlucoLab")
    dosage = DosageForm.objects.create(code="PEN055", name="Injection Pen")
    medicine = Medicine.objects.create(
        sku="MED-055-1",
        brand_name="GlucoPen 055",
        generic_name="Insulin Glargine",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="100U/mL",
        unit_price="45.00",
        reorder_level=20,
    )
    warehouse = Warehouse.objects.create(
        code="WH-055",
        name="Cold Hub 055",
        city="Seattle",
        state="WA",
        country="USA",
        supports_cold_chain=True,
    )
    approved_supplier = Supplier.objects.create(
        code="SUP-055-OK",
        name="Approved BioSupply",
        license_number="LIC-055-OK",
        email="po@approved055.test",
        lead_time_days=3,
        is_approved=True,
    )
    unapproved_supplier = Supplier.objects.create(
        code="SUP-055-NO",
        name="Pending Vendor",
        license_number="LIC-055-NO",
        email="pending@vendor055.test",
        is_approved=False,
    )
    SupplierMedicine.objects.create(
        supplier=approved_supplier,
        medicine=medicine,
        unit_cost=Decimal("28.00"),
        minimum_order_quantity=10,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)

    # Reject PO creation against unapproved supplier
    bad_po = client.post(
        "/api/v1/purchase-orders/",
        {
            "po_number": "PO-BAD-055",
            "supplier": str(unapproved_supplier.id),
            "warehouse": str(warehouse.id),
            "items": [{"medicine": str(medicine.id), "quantity_ordered": 20, "unit_cost": "28.00"}],
        },
        format="json",
    )
    assert bad_po.status_code == status.HTTP_400_BAD_REQUEST

    # Create requisition -> try PO before approval -> approve -> convert to PO
    req_resp = client.post(
        "/api/v1/purchase-requisitions/",
        {
            "requisition_number": "PR-055-01",
            "warehouse": str(warehouse.id),
            "needed_by": (date.today() + timedelta(days=7)).isoformat(),
            "items": [
                {
                    "medicine": str(medicine.id),
                    "quantity_requested": 40,
                    "estimated_unit_cost": "30.00",
                }
            ],
        },
        format="json",
    )
    req_id = req_resp.data["id"]

    not_approved = client.post(
        "/api/v1/purchase-orders/from-requisition/",
        {"requisition": req_id, "supplier": str(approved_supplier.id), "po_number": "PO-055-1"},
        format="json",
    )
    assert not_approved.status_code == status.HTTP_409_CONFLICT

    client.post(f"/api/v1/purchase-requisitions/{req_id}/approve/")
    po_resp = client.post(
        "/api/v1/purchase-orders/from-requisition/",
        {"requisition": req_id, "supplier": str(approved_supplier.id), "po_number": "po-055-01"},
        format="json",
    )
    assert po_resp.status_code == status.HTTP_201_CREATED
    assert po_resp.data["po_number"] == "PO-055-01"
    # Uses supplier catalog cost ($28.00 * 40 = $1120.00)
    assert po_resp.data["total_amount"] == "1120.00"

    req_check = client.get(f"/api/v1/purchase-requisitions/{req_id}/")
    assert req_check.data["status"] == RequisitionStatus.CONVERTED
