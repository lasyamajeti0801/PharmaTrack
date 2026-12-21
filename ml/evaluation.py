"""Honest chronological benchmark comparing baseline vs XGBoost demand models."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from xgboost import XGBRegressor

from ml.preprocessing import (
    FEATURE_COLUMNS,
    chronological_train_test_split,
    preprocess_demand_series,
)


def _compute_regression_metrics(actuals: np.ndarray, preds: np.ndarray) -> dict[str, float]:
    mae = float(mean_absolute_error(actuals, preds))
    rmse = float(root_mean_squared_error(actuals, preds))
    safe_actuals = np.where(actuals == 0, 1.0, actuals)
    mape = float(np.mean(np.abs(actuals - preds) / safe_actuals) * 100.0)
    r2 = float(r2_score(actuals, preds)) if len(actuals) >= 2 else 0.0
    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "mape_pct": round(mape, 2),
        "r2": round(r2, 3),
    }


def evaluate_models_for_sku(
    raw_df: pd.DataFrame, sku: str, test_ratio: float = 0.2
) -> dict[str, Any]:
    """Evaluate statistical baseline vs XGBoost on the identical chronological test split."""
    processed = preprocess_demand_series(raw_df)
    sku_df = processed[processed["medicine_sku"] == sku].sort_values("date").reset_index(drop=True)
    if sku_df.empty:
        raise ValueError(f"No historical demand data available for SKU '{sku}'.")

    train_df, test_df = chronological_train_test_split(sku_df, test_ratio=test_ratio)
    actuals = test_df["quantity_demanded"].to_numpy(dtype=float)

    # 1. Statistical baseline on identical train_df -> test_df split
    overall_mean = float(train_df["quantity_demanded"].mean()) or 1.0
    dow_factors = (
        train_df.groupby("day_of_week")["quantity_demanded"].mean() / overall_mean
    ).to_dict()
    trailing_avg = float(train_df["quantity_demanded"].tail(14).mean())
    baseline_preds = np.array(
        [
            max(0.0, trailing_avg * float(dow_factors.get(int(r.day_of_week), 1.0)))
            for r in test_df.itertuples()
        ]
    )
    baseline_metrics = _compute_regression_metrics(actuals, baseline_preds)

    # 2. XGBoost on identical train_df -> test_df split
    model = XGBRegressor(
        n_estimators=120,
        max_depth=4,
        learning_rate=0.06,
        subsample=0.9,
        colsample_bytree=0.9,
        random_state=42,
        n_jobs=1,
    )
    model.fit(train_df[FEATURE_COLUMNS], train_df["quantity_demanded"])
    xgb_preds = np.clip(model.predict(test_df[FEATURE_COLUMNS]), 0.0, None)
    xgb_metrics = _compute_regression_metrics(actuals, xgb_preds)

    base_rmse = baseline_metrics["rmse"] or 1e-6
    improvement_pct = round(((base_rmse - xgb_metrics["rmse"]) / base_rmse) * 100.0, 2)
    winner = "xgboost_regressor" if xgb_metrics["rmse"] <= baseline_metrics["rmse"] else "baseline"

    return {
        "medicine_sku": sku,
        "train_samples": int(len(train_df)),
        "test_samples": int(len(test_df)),
        "train_end_date": train_df["date"].max().date().isoformat(),
        "test_start_date": test_df["date"].min().date().isoformat(),
        "baseline": baseline_metrics,
        "xgboost": xgb_metrics,
        "winner": winner,
        "rmse_improvement_vs_baseline_pct": improvement_pct,
    }
