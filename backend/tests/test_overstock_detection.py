"""Tests for Task 087 overstock & expiry-waste risk detection."""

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
def test_overstock_risk_detection_calculates_excess_capital_and_expiry_risk():
    pharmacist = User.objects.create_user(
        email="pharm087@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="OVRCAT087", name="Diabetes")
    manufacturer = Manufacturer.objects.create(code="MFG087", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB087", name="Tablet")
    over_med = Medicine.objects.create(
        sku="MED-MET-500",
        brand_name="MetCare 500",
        generic_name="Metformin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="10.00",
        reorder_level=50,
    )
    warehouse = Warehouse.objects.create(
        code="WH-087",
        name="East Hub 087",
        city="Boston",
        state="MA",
        country="USA",
    )

    today = date.today()
    register_batch(
        batch_number="BAT-087-EXCESS",
        medicine=over_med,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=60),
        initial_quantity=15000,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)
    resp = client.get("/api/v1/analytics/overstock-risk/?max_cover_days=90")
    assert resp.status_code == status.HTTP_200_OK
    data = resp.data["data"]
    assert data["at_risk_count"] == 1
    row = data["overstock_risks"][0]
    assert row["medicine_sku"] == "MED-MET-500"
    assert row["excess_units"] > 0
    assert row["expiry_at_risk_units"] > 0
    assert row["risk_level"] == "high"
    assert float(row["capital_tied_up"]) > 0
