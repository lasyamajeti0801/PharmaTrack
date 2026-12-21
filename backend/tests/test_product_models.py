"""Tests for pharmaceutical product, category, manufacturer, and dosage models."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.products.models import (
    DosageForm,
    Manufacturer,
    Medicine,
    MedicineCategory,
    StorageCondition,
)


@pytest.mark.django_db
def test_create_medicine_and_auto_cold_chain_flag() -> None:
    """Verify refrigerated medicines automatically flag cold_chain_required."""
    category = MedicineCategory.objects.create(name="Biologics", code="BIO")
    manufacturer = Manufacturer.objects.create(
        name="Apex Pharma Labs",
        code="APEX",
        country="India",
        gmp_certificate_number="GMP-2026-001",
    )
    dosage = DosageForm.objects.create(
        name="Injectable Solution",
        code="INJ",
        route_of_administration="Subcutaneous",
        unit_of_measure="vial",
    )

    medicine = Medicine.objects.create(
        sku="SKU-INS-100",
        generic_name="Insulin Glargine",
        brand_name="GlargineCare",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="100 IU/mL",
        unit_price=Decimal("24.50"),
        storage_condition=StorageCondition.REFRIGERATED,
        min_storage_temp_c=Decimal("2.00"),
        max_storage_temp_c=Decimal("8.00"),
    )
    assert medicine.cold_chain_required is True
    assert str(medicine).startswith("GlargineCare")


@pytest.mark.django_db
def test_medicine_rejects_inverted_temperature_range() -> None:
    """Verify min_storage_temp_c > max_storage_temp_c raises ValidationError."""
    category = MedicineCategory.objects.create(name="Analgesics", code="ANA")
    manufacturer = Manufacturer.objects.create(name="MedCore", code="MED", country="USA")
    dosage = DosageForm.objects.create(
        name="Tablet", code="TAB", route_of_administration="Oral"
    )

    with pytest.raises(ValidationError):
        Medicine.objects.create(
            sku="SKU-BAD-TEMP",
            generic_name="Paracetamol",
            brand_name="ParaRelief",
            category=category,
            manufacturer=manufacturer,
            dosage_form=dosage,
            strength="500 mg",
            unit_price=Decimal("1.20"),
            min_storage_temp_c=Decimal("30.00"),
            max_storage_temp_c=Decimal("15.00"),
        )
