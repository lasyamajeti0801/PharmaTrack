"""Tests for Task 048 medicine recall management."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.models import BatchStatus, RecallStatus
from apps.batches.services import register_batch
from apps.inventory.models import InventoryItem, Warehouse
from apps.notifications.models import Notification, NotificationCategory
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_issue_and_complete_medicine_recall():
    qc_user = User.objects.create_user(
        email="qc048@pharmatrack.test",
        password="StrongPassword123!",
        first_name="QC",
        last_name="Officer",
        role=RoleChoices.QC_OFFICER,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="CARD048", name="Cardiology")
    manufacturer = Manufacturer.objects.create(code="MFG048", name="HeartCare")
    dosage = DosageForm.objects.create(code="CAP048", name="Capsule")
    medicine = Medicine.objects.create(
        sku="MED-048-1",
        brand_name="CardioSafe 048",
        generic_name="Atorvastatin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="20mg",
        unit_price="18.00",
        reorder_level=15,
    )
    other_med = Medicine.objects.create(
        sku="MED-048-2",
        brand_name="OtherMed 048",
        generic_name="Other",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="10mg",
        unit_price="9.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-048",
        name="North Depot 048",
        city="Chicago",
        state="IL",
        country="USA",
    )

    today = date.today()
    b1 = register_batch(
        batch_number="BAT-048-A",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=30),
        expiry_date=today + timedelta(days=200),
        initial_quantity=60,
        performed_by=qc_user,
    )
    other_batch = register_batch(
        batch_number="BAT-048-OTH",
        medicine=other_med,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=30),
        expiry_date=today + timedelta(days=200),
        initial_quantity=25,
        performed_by=qc_user,
    )

    client = APIClient()
    client.force_authenticate(user=qc_user)

    # Reject mismatched batch
    bad = client.post(
        "/api/v1/recalls/",
        {
            "recall_number": "RCL-BAD-048",
            "medicine": str(medicine.id),
            "batches": [str(other_batch.id)],
            "reason": "Mismatch check",
        },
        format="json",
    )
    assert bad.status_code == status.HTTP_400_BAD_REQUEST

    # Issue Class I recall against b1
    resp = client.post(
        "/api/v1/recalls/",
        {
            "recall_number": "RCL-2026-048",
            "medicine": str(medicine.id),
            "batches": [str(b1.id)],
            "severity": "class_i",
            "reason": "Impurity detected in stability testing",
            "regulatory_authority": "FDA",
        },
        format="json",
    )
    assert resp.status_code == status.HTTP_201_CREATED
    assert resp.data["affected_batch_numbers"] == ["BAT-048-A"]

    b1.refresh_from_db()
    assert b1.status == BatchStatus.RECALLED
    item = InventoryItem.objects.get(medicine=medicine, warehouse=warehouse, location=None)
    assert item.quantity_on_hand == 0

    assert Notification.objects.filter(
        category=NotificationCategory.RECALL,
        reference_key__startswith=f"recall:{resp.data['id']}:",
    ).count() == 3

    # FEFO allocation refuses recalled batch
    alloc = client.post(
        "/api/v1/batches/allocate-fefo/",
        {"medicine": str(medicine.id), "warehouse": str(warehouse.id), "quantity": 10},
        format="json",
    )
    assert alloc.status_code == status.HTTP_409_CONFLICT

    # Complete recall
    done = client.post(f"/api/v1/recalls/{resp.data['id']}/complete/")
    assert done.status_code == status.HTTP_200_OK
    assert done.data["data"]["status"] == RecallStatus.COMPLETED
