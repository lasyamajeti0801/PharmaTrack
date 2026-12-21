"""Tests for Task 049 damaged stock reporting and disposal."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.models import BatchStatus, DamageDisposalStatus
from apps.batches.services import register_batch
from apps.inventory.models import InventoryItem, TransactionType, Warehouse
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_damaged_stock_report_deducts_batch_and_inventory():
    wh_mgr = User.objects.create_user(
        email="whmgr049@pharmatrack.test",
        password="StrongPassword123!",
        first_name="WH",
        last_name="Manager",
        role=RoleChoices.WAREHOUSE_MANAGER,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="INJ049", name="Injectables")
    manufacturer = Manufacturer.objects.create(code="MFG049", name="SterileRx")
    dosage = DosageForm.objects.create(code="VIAL049", name="Vial")
    medicine = Medicine.objects.create(
        sku="MED-049-1",
        brand_name="SterileVial 049",
        generic_name="Ceftriaxone",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="1g",
        unit_price="24.00",
        reorder_level=10,
    )
    warehouse = Warehouse.objects.create(
        code="WH-049",
        name="South Hub 049",
        city="Atlanta",
        state="GA",
        country="USA",
    )

    today = date.today()
    batch = register_batch(
        batch_number="BAT-049-A",
        medicine=medicine,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=20),
        expiry_date=today + timedelta(days=250),
        initial_quantity=50,
        performed_by=wh_mgr,
    )

    client = APIClient()
    client.force_authenticate(user=wh_mgr)

    # Reject excess damaged report
    excess = client.post(
        "/api/v1/damaged-stock/",
        {
            "report_number": "DMG-049-BAD",
            "batch": str(batch.id),
            "quantity_damaged": 60,
            "cause": "physical_breakage",
        },
        format="json",
    )
    assert excess.status_code == status.HTTP_409_CONFLICT

    # Report partial damage (15 units)
    ok = client.post(
        "/api/v1/damaged-stock/",
        {
            "report_number": "DMG-049-01",
            "batch": str(batch.id),
            "quantity_damaged": 15,
            "cause": "physical_breakage",
            "notes": "Dropped pallet corner in receiving bay",
        },
        format="json",
    )
    assert ok.status_code == status.HTTP_201_CREATED
    assert ok.data["warehouse_code"] == "WH-049"

    batch.refresh_from_db()
    assert batch.quantity_remaining == 35
    assert batch.status == BatchStatus.ACTIVE

    item = InventoryItem.objects.get(medicine=medicine, warehouse=warehouse, location=None)
    assert item.quantity_on_hand == 35
    assert item.transactions.filter(
        transaction_type=TransactionType.STOCK_OUT, reference_number="DMG-049-01"
    ).exists()

    # Mark disposed
    disp = client.post(f"/api/v1/damaged-stock/{ok.data['id']}/dispose/")
    assert disp.status_code == status.HTTP_200_OK
    assert disp.data["data"]["disposal_status"] == DamageDisposalStatus.DISPOSED
