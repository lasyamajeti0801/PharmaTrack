"""Tests for Task 083 XGBoost time-series demand forecasting."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.analytics.models import DemandForecast
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_xgboost_forecast_endpoint_trains_predicts_and_persists():
    pharmacist = User.objects.create_user(
        email="pharm083@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    category = MedicineCategory.objects.create(code="XGCAT083", name="Antibiotics")
    manufacturer = Manufacturer.objects.create(code="MFG083", name="MedCorp")
    dosage = DosageForm.objects.create(code="TAB083", name="Tablet")
    Medicine.objects.create(
        sku="MED-AMX-500",
        brand_name="AmoxiCare 500",
        generic_name="Amoxicillin",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="500mg",
        unit_price="12.00",
        reorder_level=20,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)

    resp = client.get("/api/v1/analytics/xgboost-forecast/?sku=MED-AMX-500&horizon_days=14")
    assert resp.status_code == status.HTTP_200_OK
    payload = resp.data["data"]
    assert payload["is_synthetic_dataset"] is True
    fc = payload["forecasts"][0]
    assert fc["model_name"] == "xgboost_regressor"
    assert len(fc["daily_forecast"]) == 14
    assert len(fc["top_features"]) >= 1
    assert fc["holdout_rmse"] >= fc["holdout_mae"] >= 0
    assert DemandForecast.objects.filter(
        medicine__sku="MED-AMX-500", model_name="xgboost_regressor"
    ).exists()
