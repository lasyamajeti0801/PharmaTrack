"""Tests for batch registration, validation rules, and inventory synchronization."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import InventoryItem, Warehouse
from apps.products.models import (
    DosageForm,
    Manufacturer,
    Medicine,
    MedicineCategory,
    StorageCondition,
)

User = get_user_model()


@pytest.mark.django_db
def test_batch_registration_syncs_inventory_and_rejects_expired() -> None:
    """Verify batch registration updates InventoryItem and blocks expired or incompatible intake."""
    wh_mgr = User.objects.create_user(
        email="wh@pharmatrack.io", password="Pw123456!", role=RoleChoices.WAREHOUSE_MANAGER
    )
    cat = MedicineCategory.objects.create(name="Biologics", code="BIO")
    mfg = Manufacturer.objects.create(name="BioNova", code="BNV", country="Germany")
    dosage = DosageForm.objects.create(name="Vial", code="VIL", route_of_administration="SC")
    med = Medicine.objects.create(
        sku="SKU-REG-1",
        generic_name="Insulin",
        brand_name="InsuCare",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="100 IU/mL",
        unit_price=Decimal("25.00"),
        storage_condition=StorageCondition.REFRIGERATED,
        min_storage_temp_c=Decimal("2.00"),
        max_storage_temp_c=Decimal("8.00"),
    )
    dry_wh = Warehouse.objects.create(
        code="WH-DRY",
        name="Dry Depot",
        address="1 St",
        city="NYC",
        country="USA",
        supports_cold_chain=False,
    )
    cold_wh = Warehouse.objects.create(
        code="WH-COLD",
        name="Cold Hub",
        address="2 St",
        city="NYC",
        country="USA",
        supports_cold_chain=True,
    )

    client = APIClient()
    client.force_authenticate(user=wh_mgr)
    url = reverse("batches:batch-list")
    today = date.today()

    # Reject already-expired intake
    expired_res = client.post(
        url,
        {
            "batch_number": "lot-exp-1",
            "medicine": str(med.id),
            "warehouse": str(cold_wh.id),
            "manufacturing_date": str(today - timedelta(days=400)),
            "expiry_date": str(today - timedelta(days=1)),
            "initial_quantity": 50,
        },
        format="json",
    )
    assert expired_res.status_code == status.HTTP_400_BAD_REQUEST

    # Reject non-cold-chain warehouse for refrigerated medicine
    dry_res = client.post(
        url,
        {
            "batch_number": "lot-dry-1",
            "medicine": str(med.id),
            "warehouse": str(dry_wh.id),
            "manufacturing_date": str(today - timedelta(days=10)),
            "expiry_date": str(today + timedelta(days=180)),
            "initial_quantity": 50,
        },
        format="json",
    )
    assert dry_res.status_code == status.HTTP_400_BAD_REQUEST

    ok_res = client.post(
        url,
        {
            "batch_number": "lot-ok-001",
            "medicine": str(med.id),
            "warehouse": str(cold_wh.id),
            "manufacturing_date": str(today - timedelta(days=10)),
            "expiry_date": str(today + timedelta(days=180)),
            "initial_quantity": 250,
            "certificate_of_analysis": "COA-2026-99",
        },
        format="json",
    )
    assert ok_res.status_code == status.HTTP_201_CREATED
    assert ok_res.json()["batch_number"] == "LOT-OK-001"
    assert InventoryItem.objects.get(medicine=med, warehouse=cold_wh).quantity_on_hand == 250
