"""Tests for Task 054 purchase requisitions lifecycle."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import Warehouse
from apps.procurement.models import RequisitionStatus
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_purchase_requisition_create_submit_and_approve():
    pharmacist = User.objects.create_user(
        email="pharm054@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="PRCAT054", name="Cardiology")
    manufacturer = Manufacturer.objects.create(code="MFG054", name="MedLabs")
    dosage = DosageForm.objects.create(code="TAB054", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-054-1",
        brand_name="CardioPlus 054",
        generic_name="Lisinopril",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="10mg",
        unit_price="14.00",
        reorder_level=30,
    )
    warehouse = Warehouse.objects.create(
        code="WH-054",
        name="East Hub 054",
        city="Newark",
        state="NJ",
        country="USA",
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)

    create_resp = client.post(
        "/api/v1/purchase-requisitions/",
        {
            "requisition_number": "pr-2026-054",
            "warehouse": str(warehouse.id),
            "needed_by": (date.today() + timedelta(days=10)).isoformat(),
            "justification": "Monthly safety stock replenishment",
            "items": [
                {
                    "medicine": str(medicine.id),
                    "quantity_requested": 100,
                    "estimated_unit_cost": "8.50",
                }
            ],
        },
        format="json",
    )
    assert create_resp.status_code == status.HTTP_201_CREATED
    assert create_resp.data["requisition_number"] == "PR-2026-054"
    assert create_resp.data["total_estimated_cost"] == "850.00"
    req_id = create_resp.data["id"]

    sub_resp = client.post(f"/api/v1/purchase-requisitions/{req_id}/submit/")
    assert sub_resp.status_code == status.HTTP_200_OK
    assert sub_resp.data["data"]["status"] == RequisitionStatus.SUBMITTED

    app_resp = client.post(f"/api/v1/purchase-requisitions/{req_id}/approve/")
    assert app_resp.status_code == status.HTTP_200_OK
    assert app_resp.data["data"]["status"] == RequisitionStatus.APPROVED
