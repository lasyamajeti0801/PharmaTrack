"""Tests for Task 085 intelligent reorder recommendations."""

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
def test_reorder_recommendations_prioritize_understocked_skus():
    pharmacist = User.objects.create_user(
        email="pharm085@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="REOCAT085", name="Antibiotics")
    manufacturer = Manufacturer.objects.create(code="MFG085", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB085", name="Tablet")
    low_med = Medicine.objects.create(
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
    stocked_med = Medicine.objects.create(
        sku="MED-MET-500",
        brand_name="MetCare 500",
        generic_name="Metformin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="8.00",
        reorder_level=50,
    )
    warehouse = Warehouse.objects.create(
        code="WH-085",
        name="Central Hub 085",
        city="Boston",
        state="MA",
        country="USA",
    )

    today = date.today()
    register_batch(
        batch_number="BAT-085-LOW",
        medicine=low_med,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=15),
        expiry_date=today + timedelta(days=200),
        initial_quantity=20,
        performed_by=pharmacist,
    )
    register_batch(
        batch_number="BAT-085-HIGH",
        medicine=stocked_med,
        warehouse=warehouse,
        manufacturing_date=today - timedelta(days=15),
        expiry_date=today + timedelta(days=200),
        initial_quantity=5000,
        performed_by=pharmacist,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)
    resp = client.get("/api/v1/analytics/reorder-recommendations/?horizon_days=30")
    assert resp.status_code == status.HTTP_200_OK
    recs = {r["medicine_sku"]: r for r in resp.data["data"]["recommendations"]}

    assert recs["MED-AMX-500"]["recommended_reorder_quantity"] > 0
    assert recs["MED-AMX-500"]["priority"] in ("urgent", "recommended")
    assert recs["MED-MET-500"]["recommended_reorder_quantity"] == 0
    assert recs["MED-MET-500"]["priority"] == "healthy"
