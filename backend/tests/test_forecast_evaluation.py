"""Tests for Task 084 chronological forecast evaluation and accuracy reporting."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_forecast_evaluation_compares_baseline_and_xgboost():
    pharmacist = User.objects.create_user(
        email="pharm084@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    client = APIClient()
    client.force_authenticate(user=pharmacist)

    resp = client.get("/api/v1/analytics/evaluation/")
    assert resp.status_code == status.HTTP_200_OK
    payload = resp.data["data"]
    assert payload["is_synthetic_dataset"] is True
    assert payload["split_strategy"] == "chronological_80_20_no_shuffle"
    assert len(payload["evaluations"]) == 4

    first = payload["evaluations"][0]
    assert first["train_end_date"] < first["test_start_date"]
    assert set(first["baseline"].keys()) == {"mae", "rmse", "mape_pct", "r2"}
    assert set(first["xgboost"].keys()) == {"mae", "rmse", "mape_pct", "r2"}
    assert first["winner"] in ("xgboost_regressor", "baseline")
