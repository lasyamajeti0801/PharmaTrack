"""Tests for Task 082 statistical baseline demand forecasting."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_baseline_forecast_endpoint_produces_intervals_and_metrics():
    pharmacist = User.objects.create_user(
        email="pharm082@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    client = APIClient()
    client.force_authenticate(user=pharmacist)

    resp = client.get("/api/v1/analytics/baseline-forecast/?sku=MED-AMX-500&horizon_days=14")
    assert resp.status_code == status.HTTP_200_OK
    payload = resp.data["data"]
    assert payload["is_synthetic_dataset"] is True
    assert len(payload["forecasts"]) == 1
    fc = payload["forecasts"][0]
    assert fc["model_name"] == "seasonal_moving_average_baseline"
    assert len(fc["daily_forecast"]) == 14
    assert fc["holdout_mae"] >= 0
    first_day = fc["daily_forecast"][0]
    assert first_day["confidence_lower"] <= first_day["predicted_quantity"]

    missing = client.get("/api/v1/analytics/baseline-forecast/?sku=UNKNOWN-SKU")
    assert missing.status_code == status.HTTP_404_NOT_FOUND
