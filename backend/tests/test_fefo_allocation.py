"""Tests for Task 047 First-Expiry-First-Out (FEFO) allocation."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.models import BatchStatus, MedicineBatch
from apps.batches.services import quarantine_batch, register_batch
from apps.inventory.models import InventoryItem, Warehouse
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_fefo_allocation_skips_expired_and_quarantined_and_orders_by_earliest_expiry():
    pharmacist = User.objects.create_user(
        email="pharm047@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Pharma",
        last_name="User",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="ANALG047", name="Analgesics")
    manufacturer = Manufacturer.objects.create(code="MFG047", name="BioMed")
    dosage = DosageForm.objects.create(code="TAB047", name="Tablet")
    medicine = Medicine.objects.create(
        sku="MED-047-1",
        brand_name="PainEase 047",
        generic_name="Ibuprofen",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="400mg",
        unit_price="8.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-047",
        name="Distribution WH 047",
        city="Austin",
        state="TX",
        country="USA",
    )

    today = date.today()
    expired = register_batch(
        batch_number="BAT-047-EXP",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=400),
        expiry_date=today + timedelta(days=1),
        initial_quantity=50,
        performed_by=pharmacist,
    )
    MedicineBatch.objects.filter(pk=expired.pk).update(expiry_date=today - timedelta(days=2))

    quarantined = register_batch(
        batch_number="BAT-047-QUA",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=100),
        expiry_date=today + timedelta(days=15),
        initial_quantity=50,
        performed_by=pharmacist,
    )
    quarantine_batch(quarantined, reason="Failed moisture check", performed_by=pharmacist)

    later = register_batch(
        batch_number="BAT-047-LATE",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=300),
        initial_quantity=80,
        performed_by=pharmacist,
    )
    earlier = register_batch(
        batch_number="BAT-047-EARLY",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=40),
        expiry_date=today + timedelta(days=60),
        initial_quantity=30,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)

    # Dry-run preview does not deduct quantities
    preview = client.post(
        "/api/v1/batches/allocate-fefo/",
        {
            "medicine": str(medicine.id),
            "warehouse": str(warehouse.id),
            "quantity": 45,
            "commit": False,
        },
        format="json",
    )
    assert preview.status_code == status.HTTP_200_OK
    allocs = preview.data["data"]["allocations"]
    assert [a["batch_number"] for a in allocs] == ["BAT-047-EARLY", "BAT-047-LATE"]
    assert [a["quantity_allocated"] for a in allocs] == [30, 15]
    earlier.refresh_from_db()
    assert earlier.quantity_remaining == 30

    # Committed allocation depletes earlier batch and deducts remaining 15 from later batch
    commit_resp = client.post(
        "/api/v1/batches/allocate-fefo/",
        {
            "medicine": str(medicine.id),
            "warehouse": str(warehouse.id),
            "quantity": 45,
            "reference_number": "SO-047-1",
            "commit": True,
        },
        format="json",
    )
    assert commit_resp.status_code == status.HTTP_200_OK
    earlier.refresh_from_db()
    later.refresh_from_db()
    assert earlier.quantity_remaining == 0
    assert earlier.status == BatchStatus.DEPLETED
    assert later.quantity_remaining == 65

    item = InventoryItem.objects.get(medicine=medicine, warehouse=warehouse, location=None)
    # 50 (expired still on hand because not quarantined) + 65 remaining = 115
    assert item.quantity_on_hand == 115

    # Excessive allocation beyond valid non-expired batches fails with 409
    over = client.post(
        "/api/v1/batches/allocate-fefo/",
        {
            "medicine": str(medicine.id),
            "warehouse": str(warehouse.id),
            "quantity": 100,
            "commit": True,
        },
        format="json",
    )
    assert over.status_code == status.HTTP_409_CONFLICT
