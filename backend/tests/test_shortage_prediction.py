"""Tests for Task 086 stock shortage risk prediction."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.batches.services import register_batch
from apps.inventory.models import Warehouse
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_shortage_prediction_flags_critical_low_cover_items():
    pharmacist = User.objects.create_user(
        email="pharm086@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="SRTCAT086", name="Antibiotics")
    manufacturer = Manufacturer.objects.create(code="MFG086", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB086", name="Tablet")
    crit_med = Medicine.objects.create(
        sku="MED-AMX-500",
        brand_name="AmoxiCare 500",
        generic_name="Amoxicillin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="12.00",
        reorder_level=50,
    )
    warehouse = Warehouse.objects.create(
        code="WH-086",
        name="East Hub 086",
        city="Boston",
        state="MA",
        country="USA",
    )

    today = date.today()
    register_batch(
        batch_number="BAT-086-CRIT",
        medicine=crit_med,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=180),
        initial_quantity=30,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)
    resp = client.get("/api/v1/analytics/shortage-risk/?horizon_days=30")
    assert resp.status_code == status.HTTP_200_OK
    data = resp.data["data"]
    assert data["critical_count"] == 1
    first = data["shortage_predictions"][0]
    assert first["medicine_sku"] == "MED-AMX-500"
    assert first["risk_level"] == "critical"
    assert first["shortfall_units"] > 0
