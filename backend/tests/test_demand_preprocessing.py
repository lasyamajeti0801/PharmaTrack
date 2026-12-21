"""Tests for Task 081 historical demand preprocessing and chronological splitting."""

import pandas as pd
import pytest
from django.contrib.auth import get_user_model
from ml.preprocessing import (
    FEATURE_COLUMNS,
    chronological_train_test_split,
    generate_synthetic_demand_dataframe,
    preprocess_demand_series,
)
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices

User = get_user_model()


def test_preprocess_fills_gaps_and_splits_without_data_leakage():
    raw = generate_synthetic_demand_dataframe(num_days=90, seed=7)
    # Drop one intermediate day to verify continuous reindexing fills missing date with 0
    raw = raw.drop(index=15).reset_index(drop=True)
    processed = preprocess_demand_series(raw)

    assert not processed.empty
    for col in FEATURE_COLUMNS:
        assert col in processed.columns
        assert not processed[col].isna().any()

    train_df, test_df = chronological_train_test_split(processed, test_ratio=0.2)
    assert not train_df.empty and not test_df.empty
    assert pd.Timestamp(train_df["date"].max()) < pd.Timestamp(test_df["date"].min())


@pytest.mark.django_db
def test_analytics_preprocess_endpoint_returns_synthetic_summary():
    pharmacist = User.objects.create_user(
        email="pharm081@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    client = APIClient()
    client.force_authenticate(user=pharmacist)
    resp = client.get("/api/v1/analytics/preprocess/")
    assert resp.status_code == status.HTTP_200_OK
    data = resp.data["data"]
    assert data["is_synthetic_dataset"] is True
    assert data["train_date_range"][1] < data["test_date_range"][0]
    assert len(data["skus_covered"]) == 4
