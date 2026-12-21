"""Tests for manufacturing date validation, shelf-life metrics, and date filters."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.models import MedicineBatch
from apps.inventory.models import Warehouse
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_manufacturing_date_future_rejected_and_shelf_life_filtered() -> None:
    """Verify future manufacturing dates are blocked and date range filters work."""
    wh_mgr = User.objects.create_user(
        email="wh@pharmatrack.io", password="Pw123456!", role=RoleChoices.WAREHOUSE_MANAGER
    )
    cat = MedicineCategory.objects.create(name="Antibiotics", code="ABX")
    mfg = Manufacturer.objects.create(name="Apex", code="APX", country="India")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    med = Medicine.objects.create(
        sku="SKU-MFG-1",
        generic_name="Amoxicillin",
        brand_name="Amoxil",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="500 mg",
        unit_price=Decimal("4.50"),
    )
    wh = Warehouse.objects.create(
        code="WH-MFG", name="Mfg Hub", address="1 St", city="NYC", country="USA"
    )
    today = date.today()

    client = APIClient()
    client.force_authenticate(user=wh_mgr)
    url = reverse("batches:batch-list")

    bad_res = client.post(
        url,
        {
            "batch_number": "LOT-FUTURE-1",
            "medicine": str(med.id),
            "warehouse": str(wh.id),
            "manufacturing_date": str(today + timedelta(days=2)),
            "expiry_date": str(today + timedelta(days=200)),
            "initial_quantity": 40,
        },
        format="json",
    )
    assert bad_res.status_code == status.HTTP_400_BAD_REQUEST

    MedicineBatch.objects.create(
        batch_number="LOT-OLD-MFG",
        medicine=med,
        warehouse=wh,
        manufacturing_date=today - timedelta(days=100),
        expiry_date=today + timedelta(days=100),
        initial_quantity=100,
        quantity_remaining=100,
    )
    MedicineBatch.objects.create(
        batch_number="LOT-NEW-MFG",
        medicine=med,
        warehouse=wh,
        manufacturing_date=today - timedelta(days=5),
        expiry_date=today + timedelta(days=195),
        initial_quantity=100,
        quantity_remaining=100,
    )

    filt_res = client.get(url, {"manufactured_after": str(today - timedelta(days=10))})
    assert filt_res.status_code == status.HTTP_200_OK
    assert filt_res.json()["count"] == 1
    row = filt_res.json()["results"][0]
    assert row["batch_number"] == "LOT-NEW-MFG"
    assert row["shelf_life_days"] == 200
    assert row["remaining_shelf_life_pct"] > 95.0
