"""Tests for MedicineBatch model constraints and lifecycle helpers."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.batches.models import BatchStatus, MedicineBatch
from apps.inventory.models import Warehouse
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory


def _setup_med_and_wh():
    cat = MedicineCategory.objects.create(name="Antibiotics", code="ABX")
    mfg = Manufacturer.objects.create(name="Apex", code="APX", country="India")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    med = Medicine.objects.create(
        sku="SKU-BCH-1",
        generic_name="Amoxicillin",
        brand_name="Amoxil",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="500 mg",
        unit_price=Decimal("4.50"),
    )
    wh = Warehouse.objects.create(
        code="WH-BCH", name="Batch Hub", address="1 St", city="NYC", country="USA"
    )
    return med, wh


@pytest.mark.django_db
def test_batch_creation_and_allocatable_property() -> None:
    """Verify valid batch creation and expiry/status allocatability checks."""
    med, wh = _setup_med_and_wh()
    today = date.today()
    active_batch = MedicineBatch.objects.create(
        batch_number="LOT-2026-001",
        medicine=med,
        warehouse=wh,
        manufacturing_date=today - timedelta(days=30),
        expiry_date=today + timedelta(days=365),
        initial_quantity=500,
        quantity_remaining=500,
    )
    assert active_batch.is_expired is False
    assert active_batch.is_allocatable is True

    expired_batch = MedicineBatch.objects.create(
        batch_number="LOT-2025-OLD",
        medicine=med,
        warehouse=wh,
        manufacturing_date=today - timedelta(days=400),
        expiry_date=today - timedelta(days=1),
        initial_quantity=100,
        quantity_remaining=100,
        status=BatchStatus.ACTIVE,
    )
    assert expired_batch.is_expired is True
    assert expired_batch.is_allocatable is False


@pytest.mark.django_db
def test_batch_rejects_expiry_before_manufacturing_and_over_remaining() -> None:
    """Verify batch validation blocks invalid dates and remaining > initial."""
    med, wh = _setup_med_and_wh()
    today = date.today()

    with pytest.raises(ValidationError):
        MedicineBatch.objects.create(
            batch_number="LOT-BAD-DATE",
            medicine=med,
            warehouse=wh,
            manufacturing_date=today,
            expiry_date=today - timedelta(days=1),
            initial_quantity=100,
            quantity_remaining=100,
        )

    with pytest.raises(ValidationError):
        MedicineBatch.objects.create(
            batch_number="LOT-BAD-QTY",
            medicine=med,
            warehouse=wh,
            manufacturing_date=today - timedelta(days=10),
            expiry_date=today + timedelta(days=90),
            initial_quantity=100,
            quantity_remaining=150,
        )
