"""XGBoost time-series demand prediction with chronological holdout validation."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from xgboost import XGBRegressor

from ml.preprocessing import (
    FEATURE_COLUMNS,
    chronological_train_test_split,
    preprocess_demand_series,
)


def forecast_xgboost_sku(
    raw_df: pd.DataFrame,
    sku: str,
    horizon_days: int = 30,
    random_state: int = 42,
) -> dict[str, Any]:
    """Train XGBRegressor on chronological past demand and auto-regress future demand."""
    processed = preprocess_demand_series(raw_df)
    sku_df = processed[processed["medicine_sku"] == sku].sort_values("date").reset_index(drop=True)
    if sku_df.empty:
        raise ValueError(f"No historical demand data available for SKU '{sku}'.")

    train_df, test_df = chronological_train_test_split(sku_df, test_ratio=0.2)

    eval_model = XGBRegressor(
        n_estimators=120,
        max_depth=4,
        learning_rate=0.06,
        subsample=0.9,
        colsample_bytree=0.9,
        random_state=random_state,
        n_jobs=1,
    )
    eval_model.fit(train_df[FEATURE_COLUMNS], train_df["quantity_demanded"])
    test_preds = np.clip(eval_model.predict(test_df[FEATURE_COLUMNS]), 0.0, None)
    actuals = test_df["quantity_demanded"].to_numpy(dtype=float)

    mae = float(mean_absolute_error(actuals, test_preds))
    rmse = float(root_mean_squared_error(actuals, test_preds))
    residual_std = float(np.std(actuals - test_preds)) if len(actuals) > 1 else max(1.0, mae)

    # Fit final production model on complete observed history before future autoregressive loop
    final_model = XGBRegressor(
        n_estimators=140,
        max_depth=4,
        learning_rate=0.06,
        subsample=0.9,
        colsample_bytree=0.9,
        random_state=random_state,
        n_jobs=1,
    )
    final_model.fit(sku_df[FEATURE_COLUMNS], sku_df["quantity_demanded"])

    history = sku_df["quantity_demanded"].to_numpy(dtype=float).tolist()
    last_date = sku_df["date"].max().date()
    daily_series: list[dict[str, Any]] = []

    for step in range(1, horizon_days + 1):
        target_date = last_date + timedelta(days=step)
        doy = target_date.timetuple().tm_yday
        dow = target_date.weekday()
        recent_7 = history[-7:] if len(history) >= 7 else history
        row_features = pd.DataFrame(
            [
                {
                    "day_of_week": dow,
                    "month": target_date.month,
                    "day_of_year": doy,
                    "is_weekend": int(dow >= 5),
                    "sin_doy": float(np.sin(2.0 * np.pi * doy / 365.25)),
                    "cos_doy": float(np.cos(2.0 * np.pi * doy / 365.25)),
                    "lag_1": history[-1],
                    "lag_7": history[-7] if len(history) >= 7 else history[0],
                    "lag_14": history[-14] if len(history) >= 14 else history[0],
                    "rolling_mean_7": float(np.mean(recent_7)),
                    "rolling_std_7": float(np.std(recent_7)) if len(recent_7) > 1 else 0.0,
                }
            ]
        )[FEATURE_COLUMNS]

        pred = max(0.0, float(final_model.predict(row_features)[0]))
        history.append(pred)
        # Prediction interval widens modestly with forecast horizon step
        horizon_scale = np.sqrt(1.0 + (step / max(7.0, float(horizon_days))))
        margin = 1.645 * residual_std * float(horizon_scale)
        daily_series.append(
            {
                "date": target_date.isoformat(),
                "predicted_quantity": round(pred, 2),
                "confidence_lower": round(max(0.0, pred - margin), 2),
                "confidence_upper": round(pred + margin, 2),
            }
        )

    importances = {
        feat: round(float(score), 4)
        for feat, score in sorted(
            zip(FEATURE_COLUMNS, final_model.feature_importances_, strict=True),
            key=lambda kv: kv[1],
            reverse=True,
        )[:5]
    }
    total_pred = sum(item["predicted_quantity"] for item in daily_series)
    return {
        "model_name": "xgboost_regressor",
        "medicine_sku": sku,
        "horizon_days": horizon_days,
        "predicted_daily_avg": round(total_pred / max(1, horizon_days), 2),
        "predicted_total_demand": round(total_pred, 2),
        "holdout_mae": round(mae, 3),
        "holdout_rmse": round(rmse, 3),
        "top_features": importances,
        "daily_forecast": daily_series,
    }
