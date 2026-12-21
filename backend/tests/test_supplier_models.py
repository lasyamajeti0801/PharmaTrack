"""Tests for Task 051 supplier and catalog offering database models."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.procurement.models import Supplier, SupplierMedicine
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory


@pytest.mark.django_db
def test_supplier_and_medicine_offering_constraints():
    category = MedicineCategory.objects.create(code="SUP051", name="Respiratory")
    manufacturer = Manufacturer.objects.create(code="MFG051", name="AirCare Labs")
    dosage = DosageForm.objects.create(code="INH051", name="Inhaler")
    medicine = Medicine.objects.create(
        sku="MED-051-1",
        brand_name="BreatheFree 051",
        generic_name="Albuterol",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="90mcg",
        unit_price="32.00",
        reorder_level=20,
    )

    supplier = Supplier.objects.create(
        code="SUP-051",
        name="MedDirect Global",
        license_number="LIC-FDA-051",
        email="orders@meddirect.test",
        payment_terms_days=45,
        lead_time_days=5,
        is_approved=True,
    )
    offering = SupplierMedicine.objects.create(
        supplier=supplier,
        medicine=medicine,
        unit_cost=Decimal("21.50"),
        minimum_order_quantity=10,
        lead_time_days=4,
        is_preferred=True,
    )
    assert offering.unit_cost == Decimal("21.50")
    assert supplier.catalog_items.count() == 1

    with pytest.raises(ValidationError):
        SupplierMedicine.objects.create(
            supplier=supplier,
            medicine=medicine,
            unit_cost=Decimal("20.00"),
            minimum_order_quantity=5,
        )
