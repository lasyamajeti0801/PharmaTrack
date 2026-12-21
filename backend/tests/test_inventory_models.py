"""Tests for inventory database models, check constraints, and idempotency."""

from decimal import Decimal

import pytest
from django.db import IntegrityError

from apps.inventory.models import (
    InventoryItem,
    StockTransaction,
    TransactionType,
    Warehouse,
    WarehouseLocation,
)
from apps.products.models import (
    DosageForm,
    Manufacturer,
    Medicine,
    MedicineCategory,
    StorageCondition,
)


def _create_sample_medicine() -> Medicine:
    cat = MedicineCategory.objects.create(name="Analgesics", code="ANA")
    mfg = Manufacturer.objects.create(name="MedCore", code="MED", country="USA")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    return Medicine.objects.create(
        sku="SKU-PARA-500",
        generic_name="Paracetamol",
        brand_name="ParaRelief",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="500 mg",
        unit_price=Decimal("2.50"),
    )


@pytest.mark.django_db
def test_inventory_constraints_and_available_quantity() -> None:
    """Verify available_quantity and reserved <= on_hand DB check constraint."""
    med = _create_sample_medicine()
    wh = Warehouse.objects.create(
        code="WH-CEN", name="Central Hub", address="1 Main", city="NYC", country="USA"
    )
    loc = WarehouseLocation.objects.create(
        warehouse=wh,
        code="A1-01",
        zone_name="Ambient Zone",
        storage_condition=StorageCondition.AMBIENT,
    )
    item = InventoryItem.objects.create(
        medicine=med, warehouse=wh, location=loc, quantity_on_hand=100, reserved_quantity=25
    )
    assert item.available_quantity == 75

    with pytest.raises(IntegrityError):
        InventoryItem.objects.create(
            medicine=med, warehouse=wh, location=None, quantity_on_hand=10, reserved_quantity=20
        )


@pytest.mark.django_db
def test_stock_transaction_unique_idempotency_key() -> None:
    """Verify duplicate idempotency_key is rejected by the database."""
    med = _create_sample_medicine()
    wh = Warehouse.objects.create(
        code="WH-EAST", name="East Hub", address="2 Elm", city="Boston", country="USA"
    )
    item = InventoryItem.objects.create(medicine=med, warehouse=wh, quantity_on_hand=50)

    StockTransaction.objects.create(
        inventory_item=item,
        medicine=med,
        warehouse=wh,
        transaction_type=TransactionType.STOCK_IN,
        quantity_delta=50,
        balance_after=50,
        idempotency_key="tx-unique-001",
    )

    with pytest.raises(IntegrityError):
        StockTransaction.objects.create(
            inventory_item=item,
            medicine=med,
            warehouse=wh,
            transaction_type=TransactionType.STOCK_IN,
            quantity_delta=50,
            balance_after=100,
            idempotency_key="tx-unique-001",
        )
