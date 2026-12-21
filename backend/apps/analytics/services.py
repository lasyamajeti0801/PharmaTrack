"""Analytics service wrappers integrating ml/ pipeline with Django ORM & datasets."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from django.conf import settings
from ml.baseline import forecast_baseline_sku
from ml.evaluation import evaluate_models_for_sku
from ml.preprocessing import (
    FEATURE_COLUMNS,
    chronological_train_test_split,
    generate_synthetic_demand_dataframe,
    preprocess_demand_series,
    save_synthetic_dataset,
)
from ml.xgboost_forecaster import forecast_xgboost_sku

from apps.products.models import Medicine

from .models import DemandForecast

DATASET_PATH = Path(settings.BASE_DIR).parent / "datasets" / "synthetic_pharma_demand.csv"


def load_or_generate_demand_df() -> tuple[pd.DataFrame, bool]:
    """Load synthetic dataset from disk (creating if absent) clearly marked is_synthetic."""
    if not DATASET_PATH.exists():
        save_synthetic_dataset(DATASET_PATH)
    df = pd.read_csv(DATASET_PATH)
    is_synthetic = bool(df.get("is_synthetic", pd.Series([True])).iloc[0])
    return df, is_synthetic


def run_preprocessing_summary() -> dict[str, Any]:
    """Execute demand preprocessing and chronological split and return diagnostic summary."""
    raw_df, is_synthetic = load_or_generate_demand_df()
    processed = preprocess_demand_series(raw_df)
    train_df, test_df = chronological_train_test_split(processed, test_ratio=0.2)
    return {
        "is_synthetic_dataset": is_synthetic,
        "dataset_path": str(DATASET_PATH.name),
        "raw_rows": int(len(raw_df)),
        "processed_rows": int(len(processed)),
        "train_rows": int(len(train_df)),
        "test_rows": int(len(test_df)),
        "train_date_range": [
            train_df["date"].min().date().isoformat(),
            train_df["date"].max().date().isoformat(),
        ],
        "test_date_range": [
            test_df["date"].min().date().isoformat(),
            test_df["date"].max().date().isoformat(),
        ],
        "feature_columns": FEATURE_COLUMNS,
        "skus_covered": sorted(processed["medicine_sku"].unique().tolist()),
    }


def run_baseline_forecast(sku: str | None = None, horizon_days: int = 30) -> dict[str, Any]:
    """Run statistical baseline forecast for a target SKU or across all dataset SKUs."""
    raw_df, is_synthetic = load_or_generate_demand_df()
    skus = [sku] if sku else sorted(raw_df["medicine_sku"].unique().tolist())
    forecasts = [forecast_baseline_sku(raw_df, s, horizon_days=horizon_days) for s in skus]
    return {
        "is_synthetic_dataset": is_synthetic,
        "limitations_note": (
            "Statistical baseline estimates assume stationary recent trends; "
            "not validated for clinical use."
        ),
        "forecasts": forecasts,
    }


def run_xgboost_forecast(
    sku: str | None = None, horizon_days: int = 30, persist: bool = True
) -> dict[str, Any]:
    """Run XGBoost time-series demand prediction and optionally persist DB forecast records."""
    raw_df, is_synthetic = load_or_generate_demand_df()
    skus = [sku] if sku else sorted(raw_df["medicine_sku"].unique().tolist())
    forecasts = [forecast_xgboost_sku(raw_df, s, horizon_days=horizon_days) for s in skus]

    if persist:
        med_by_sku = {m.sku: m for m in Medicine.objects.filter(sku__in=skus)}
        for fc in forecasts:
            med = med_by_sku.get(fc["medicine_sku"])
            if med is not None and fc["daily_forecast"]:
                DemandForecast.objects.create(
                    medicine=med,
                    model_name=fc["model_name"],
                    forecast_horizon_days=horizon_days,
                    predicted_daily_demand=fc["predicted_daily_avg"],
                    predicted_total_demand=fc["predicted_total_demand"],
                    confidence_lower=sum(d["confidence_lower"] for d in fc["daily_forecast"]),
                    confidence_upper=sum(d["confidence_upper"] for d in fc["daily_forecast"]),
                    mae=fc["holdout_mae"],
                    rmse=fc["holdout_rmse"],
                    is_synthetic_data=is_synthetic,
                )

    return {
        "is_synthetic_dataset": is_synthetic,
        "limitations_note": (
            "Forecasts use chronological splits on synthetic/historical demand and reflect "
            "uncertainty widening over longer horizons; not clinically validated."
        ),
        "forecasts": forecasts,
    }


def run_forecast_evaluation(sku: str | None = None) -> dict[str, Any]:
    """Compare baseline vs XGBoost honestly on chronological holdout periods."""
    raw_df, is_synthetic = load_or_generate_demand_df()
    skus = [sku] if sku else sorted(raw_df["medicine_sku"].unique().tolist())
    evaluations = [evaluate_models_for_sku(raw_df, s) for s in skus]
    return {
        "is_synthetic_dataset": is_synthetic,
        "split_strategy": "chronological_80_20_no_shuffle",
        "disclaimer": (
            "Evaluation metrics reflect empirical performance on synthetic or limited historical "
            "demand series and do not represent clinical or therapeutic validation."
        ),
        "evaluations": evaluations,
    }


__all__ = [
    "generate_synthetic_demand_dataframe",
    "load_or_generate_demand_df",
    "run_baseline_forecast",
    "run_forecast_evaluation",
    "run_preprocessing_summary",
    "run_xgboost_forecast",
]
