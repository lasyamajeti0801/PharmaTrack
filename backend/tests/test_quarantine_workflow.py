"""Tests for Task 046 expired medicine quarantine workflow."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.models import BatchStatus, MedicineBatch
from apps.batches.services import register_batch
from apps.inventory.models import InventoryItem, TransactionType, Warehouse
from apps.notifications.models import Notification
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_quarantine_batch_and_expired_sweep():
    qc_user = User.objects.create_user(
        email="qc046@pharmatrack.test",
        password="StrongPassword123!",
        first_name="QC",
        last_name="Officer",
        role=RoleChoices.QC_OFFICER,
        is_active=True,
    )
    distributor = User.objects.create_user(
        email="dist046@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Dist",
        last_name="User",
        role=RoleChoices.DISTRIBUTOR,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="ANTIB046", name="Antibiotics")
    manufacturer = Manufacturer.objects.create(code="MFG046", name="PharmaLab")
    dosage = DosageForm.objects.create(code="TAB046", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-046-1",
        brand_name="Amoxil 046",
        generic_name="Amoxicillin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="12.50",
        reorder_level=20,
    )
    warehouse = Warehouse.objects.create(
        code="WH-046",
        name="Central Hub 046",
        city="Boston",
        state="MA",
        country="USA",
    )

    today = date.today()
    active_batch = register_batch(
        batch_number="BAT-046-ACT",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=90),
        expiry_date=today + timedelta(days=180),
        initial_quantity=100,
        performed_by=qc_user,
    )
    expired_batch = register_batch(
        batch_number="BAT-046-EXP",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=365),
        expiry_date=today + timedelta(days=5),
        initial_quantity=40,
        performed_by=qc_user,
    )
    # Simulate clock passing expiry date after initial receipt
    MedicineBatch.objects.filter(pk=expired_batch.pk).update(
        expiry_date=today - timedelta(days=1)
    )

    client = APIClient()
    client.force_authenticate(user=distributor)
    forbidden = client.post("/api/v1/batches/quarantine-expired/")
    assert forbidden.status_code == status.HTTP_403_FORBIDDEN

    client.force_authenticate(user=qc_user)
    sweep_resp = client.post("/api/v1/batches/quarantine-expired/")
    assert sweep_resp.status_code == status.HTTP_200_OK
    assert sweep_resp.data["data"]["quarantined_count"] == 1
    assert sweep_resp.data["data"]["batch_numbers"] == ["BAT-046-EXP"]

    expired_batch.refresh_from_db()
    assert expired_batch.status == BatchStatus.QUARANTINED
    assert not expired_batch.is_allocatable

    item = InventoryItem.objects.get(medicine=medicine, warehouse=warehouse, location=None)
    assert item.quantity_on_hand == 100
    assert item.transactions.filter(
        transaction_type=TransactionType.STOCK_OUT, reference_number="BAT-046-EXP"
    ).exists()
    assert Notification.objects.filter(reference_key=f"quarantine:{expired_batch.id}").exists()

    # Duplicate manual quarantine returns 409 conflict
    dup_resp = client.post(
        f"/api/v1/batches/{expired_batch.id}/quarantine/",
        {"reason": "Repeat quarantine"},
        format="json",
    )
    assert dup_resp.status_code == status.HTTP_409_CONFLICT

    # Manual quarantine on active batch succeeds
    manual_resp = client.post(
        f"/api/v1/batches/{active_batch.id}/quarantine/",
        {"reason": "Visual packaging defect"},
        format="json",
    )
    assert manual_resp.status_code == status.HTTP_200_OK
    active_batch.refresh_from_db()
    assert active_batch.status == BatchStatus.QUARANTINED
    item.refresh_from_db()
    assert item.quantity_on_hand == 0
