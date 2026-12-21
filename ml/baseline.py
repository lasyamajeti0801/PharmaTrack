"""Statistical baseline demand forecaster (rolling seasonal average)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import numpy as np
import pandas as pd

from ml.preprocessing import chronological_train_test_split, preprocess_demand_series


def forecast_baseline_sku(
    raw_df: pd.DataFrame,
    sku: str,
    horizon_days: int = 30,
    window_days: int = 14,
) -> dict[str, Any]:
    """Generate statistical moving-average + day-of-week seasonal baseline forecast."""
    processed = preprocess_demand_series(raw_df)
    sku_df = processed[processed["medicine_sku"] == sku].sort_values("date").reset_index(drop=True)
    if sku_df.empty:
        raise ValueError(f"No historical demand data available for SKU '{sku}'.")

    train_df, test_df = chronological_train_test_split(sku_df, test_ratio=0.2)

    # Fit simple day-of-week multipliers + trailing moving average strictly on train_df
    overall_mean = float(train_df["quantity_demanded"].mean()) or 1.0
    dow_factors = (
        train_df.groupby("day_of_week")["quantity_demanded"].mean() / overall_mean
    ).to_dict()

    trailing_avg = float(train_df["quantity_demanded"].tail(window_days).mean())
    test_preds = np.array(
        [
            max(0.0, trailing_avg * float(dow_factors.get(int(row.day_of_week), 1.0)))
            for row in test_df.itertuples()
        ]
    )
    actuals = test_df["quantity_demanded"].to_numpy(dtype=float)
    residuals = actuals - test_preds
    mae = float(np.mean(np.abs(residuals)))
    rmse = float(np.sqrt(np.mean(residuals**2)))
    residual_std = float(np.std(residuals)) if len(residuals) > 1 else max(1.0, trailing_avg * 0.1)

    # Refit trailing anchor across all observed history up to last_date for future horizon
    recent_avg = float(sku_df["quantity_demanded"].tail(window_days).mean())
    full_mean = float(sku_df["quantity_demanded"].mean()) or 1.0
    full_dow = (sku_df.groupby("day_of_week")["quantity_demanded"].mean() / full_mean).to_dict()
    last_date = sku_df["date"].max().date()

    daily_series: list[dict[str, Any]] = []
    for step in range(1, horizon_days + 1):
        target_date = last_date + timedelta(days=step)
        dow = target_date.weekday()
        point = max(0.0, recent_avg * float(full_dow.get(dow, 1.0)))
        margin = 1.645 * residual_std  # ~90% normal interval
        daily_series.append(
            {
                "date": target_date.isoformat(),
                "predicted_quantity": round(point, 2),
                "confidence_lower": round(max(0.0, point - margin), 2),
                "confidence_upper": round(point + margin, 2),
            }
        )

    total_pred = sum(item["predicted_quantity"] for item in daily_series)
    return {
        "model_name": "seasonal_moving_average_baseline",
        "medicine_sku": sku,
        "horizon_days": horizon_days,
        "predicted_daily_avg": round(total_pred / max(1, horizon_days), 2),
        "predicted_total_demand": round(total_pred, 2),
        "holdout_mae": round(mae, 3),
        "holdout_rmse": round(rmse, 3),
        "daily_forecast": daily_series,
    }
