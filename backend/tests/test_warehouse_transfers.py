"""Tests for atomic inter-warehouse stock transfers and cold-chain enforcement."""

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
def test_inter_warehouse_transfer_and_cold_chain_guard() -> None:
    """Verify atomic transfer updates both balances and blocks unsafe cold-chain moves."""
    wh_mgr = User.objects.create_user(
        email="wh@pharmatrack.io", password="Pw123456!", role=RoleChoices.WAREHOUSE_MANAGER
    )
    cat = MedicineCategory.objects.create(name="Vaccines", code="VAC")
    mfg = Manufacturer.objects.create(name="BioNova", code="BNV", country="Germany")
    dosage = DosageForm.objects.create(name="Vial", code="VIL", route_of_administration="IM")
    med = Medicine.objects.create(
        sku="SKU-VAC-01",
        generic_name="Vaccine Alpha",
        brand_name="AlphaVax",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="0.5 mL",
        unit_price=Decimal("35.00"),
        storage_condition=StorageCondition.REFRIGERATED,
        min_storage_temp_c=Decimal("2.00"),
        max_storage_temp_c=Decimal("8.00"),
    )

    wh_src = Warehouse.objects.create(
        code="WH-A", name="Cold Hub A", address="1 A", city="NYC", country="USA",
        supports_cold_chain=True,
    )
    wh_cold_dst = Warehouse.objects.create(
        code="WH-B", name="Cold Hub B", address="2 B", city="Boston", country="USA",
        supports_cold_chain=True,
    )
    wh_dry_dst = Warehouse.objects.create(
        code="WH-C", name="Dry Depot C", address="3 C", city="Miami", country="USA",
        supports_cold_chain=False,
    )
    InventoryItem.objects.create(medicine=med, warehouse=wh_src, quantity_on_hand=200)

    client = APIClient()
    client.force_authenticate(user=wh_mgr)
    url = reverse("inventory:stock-transfer")

    # Reject transfer of cold-chain vaccine to non-cold-chain warehouse
    bad_res = client.post(
        url,
        {
            "medicine": str(med.id),
            "source_warehouse": str(wh_src.id),
            "destination_warehouse": str(wh_dry_dst.id),
            "quantity": 50,
        },
        format="json",
    )
    assert bad_res.status_code == status.HTTP_400_BAD_REQUEST

    ok_res = client.post(
        url,
        {
            "medicine": str(med.id),
            "source_warehouse": str(wh_src.id),
            "destination_warehouse": str(wh_cold_dst.id),
            "quantity": 75,
            "idempotency_key": "trf-001",
        },
        format="json",
    )
    assert ok_res.status_code == status.HTTP_200_OK
    assert InventoryItem.objects.get(medicine=med, warehouse=wh_src).quantity_on_hand == 125
    assert InventoryItem.objects.get(medicine=med, warehouse=wh_cold_dst).quantity_on_hand == 75
