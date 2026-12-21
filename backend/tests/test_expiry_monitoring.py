"""Tests for expiry monitoring windows and expired batch detection."""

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
def test_expiry_monitoring_buckets_and_expired_endpoint() -> None:
    """Verify /batches/expiring/ and /batches/expired/ categorize lots accurately."""
    auditor = User.objects.create_user(
        email="aud@pharmatrack.io", password="Pw123456!", role=RoleChoices.AUDITOR
    )
    cat = MedicineCategory.objects.create(name="Antibiotics", code="ABX")
    mfg = Manufacturer.objects.create(name="Apex", code="APX", country="India")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    med = Medicine.objects.create(
        sku="SKU-EXP-MON",
        generic_name="Amoxicillin",
        brand_name="Amoxil",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="500 mg",
        unit_price=Decimal("4.50"),
    )
    wh = Warehouse.objects.create(
        code="WH-EXP", name="Exp Hub", address="1 St", city="NYC", country="USA"
    )
    today = date.today()

    MedicineBatch.objects.create(
        batch_number="LOT-ALREADY-EXP",
        medicine=med,
        warehouse=wh,
        manufacturing_date=today - timedelta(days=300),
        expiry_date=today - timedelta(days=2),
        initial_quantity=20,
        quantity_remaining=20,
    )
    MedicineBatch.objects.create(
        batch_number="LOT-15D",
        medicine=med,
        warehouse=wh,
        manufacturing_date=today - timedelta(days=100),
        expiry_date=today + timedelta(days=15),
        initial_quantity=40,
        quantity_remaining=40,
    )
    MedicineBatch.objects.create(
        batch_number="LOT-75D",
        medicine=med,
        warehouse=wh,
        manufacturing_date=today - timedelta(days=50),
        expiry_date=today + timedelta(days=75),
        initial_quantity=60,
        quantity_remaining=60,
    )

    client = APIClient()
    client.force_authenticate(user=auditor)

    exp_30 = client.get(reverse("batches:batch-expiring"), {"days": 30})
    assert exp_30.status_code == status.HTTP_200_OK
    payload = exp_30.json()["data"]
    assert payload["count"] == 1
    assert payload["batches"][0]["batch_number"] == "LOT-15D"
    assert payload["summary"]["within_30_days"] == 1
    assert payload["summary"]["within_90_days"] == 2
    assert payload["summary"]["expired_count"] == 1

    expired_res = client.get(reverse("batches:batch-expired"))
    assert expired_res.status_code == status.HTTP_200_OK
    assert expired_res.json()["data"]["count"] == 1
    assert expired_res.json()["data"]["batches"][0]["batch_number"] == "LOT-ALREADY-EXP"
