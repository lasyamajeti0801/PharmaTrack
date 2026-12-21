"""Chronological preprocessing and lag-feature engineering for demand forecasting."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

FEATURE_COLUMNS = [
    "day_of_week",
    "month",
    "day_of_year",
    "is_weekend",
    "sin_doy",
    "cos_doy",
    "lag_1",
    "lag_7",
    "lag_14",
    "rolling_mean_7",
    "rolling_std_7",
]


def generate_synthetic_demand_dataframe(
    num_days: int = 365,
    start_date: date | None = None,
    seed: int = 42,
) -> pd.DataFrame:
    """Generate a clearly labeled synthetic daily institutional medicine demand dataset."""
    rng = np.random.default_rng(seed)
    start = start_date or (date(2026, 1, 1) - timedelta(days=num_days))
    skus = [
        ("MED-AMX-500", "WH-CEN", 65.0, 18.0, 0.04),
        ("MED-INS-100", "WH-COLD", 42.0, 6.0, 0.03),
        ("MED-MET-500", "WH-CEN", 85.0, 10.0, 0.05),
        ("MED-AZI-250", "WH-EAST", 48.0, 22.0, 0.02),
    ]
    rows: list[dict] = []
    for day_idx in range(num_days):
        cur_date = start + timedelta(days=day_idx)
        doy = cur_date.timetuple().tm_yday
        dow = cur_date.weekday()
        weekend_factor = 0.72 if dow >= 5 else 1.05
        for sku, wh_code, base, seasonal_amp, trend in skus:
            seasonal = seasonal_amp * np.sin((2.0 * np.pi * doy) / 365.0 + 0.8)
            noise = rng.normal(0.0, base * 0.08)
            qty = max(1, int(round((base + seasonal + (day_idx * trend) + noise) * weekend_factor)))
            rows.append(
                {
                    "date": cur_date.isoformat(),
                    "medicine_sku": sku,
                    "warehouse_code": wh_code,
                    "quantity_demanded": qty,
                    "is_synthetic": True,
                }
            )
    return pd.DataFrame(rows)


def save_synthetic_dataset(output_path: Path, num_days: int = 365, seed: int = 42) -> Path:
    """Persist synthetic pharmaceutical demand CSV dataset to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df = generate_synthetic_demand_dataframe(num_days=num_days, seed=seed)
    df.to_csv(output_path, index=False)
    return output_path


def preprocess_demand_series(df: pd.DataFrame) -> pd.DataFrame:
    """Clean, gap-fill, sort chronologically, and build leak-free lag/seasonal features."""
    required = {"date", "medicine_sku", "quantity_demanded"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required demand columns: {sorted(missing)}")

    work = df.copy()
    if "warehouse_code" not in work.columns:
        work["warehouse_code"] = "ALL"

    work["date"] = pd.to_datetime(work["date"])
    work["quantity_demanded"] = pd.to_numeric(work["quantity_demanded"], errors="coerce").fillna(
        0.0
    )
    work["quantity_demanded"] = work["quantity_demanded"].clip(lower=0.0)

    processed_frames: list[pd.DataFrame] = []
    for (sku, wh), grp in work.groupby(["medicine_sku", "warehouse_code"], sort=True):
        agg = grp.groupby("date", as_index=False)["quantity_demanded"].sum()
        full_idx = pd.date_range(agg["date"].min(), agg["date"].max(), freq="D")
        reindexed = (
            agg.set_index("date")
            .reindex(full_idx, fill_value=0.0)
            .rename_axis("date")
            .reset_index()
        )
        reindexed["medicine_sku"] = sku
        reindexed["warehouse_code"] = wh
        reindexed = reindexed.sort_values("date").reset_index(drop=True)

        # Strictly backward-looking lag & rolling features (shifted >= 1 day to avoid leakage)
        reindexed["lag_1"] = reindexed["quantity_demanded"].shift(1)
        reindexed["lag_7"] = reindexed["quantity_demanded"].shift(7)
        reindexed["lag_14"] = reindexed["quantity_demanded"].shift(14)
        shifted = reindexed["quantity_demanded"].shift(1)
        reindexed["rolling_mean_7"] = shifted.rolling(window=7, min_periods=1).mean()
        reindexed["rolling_std_7"] = shifted.rolling(window=7, min_periods=1).std().fillna(0.0)

        reindexed["day_of_week"] = reindexed["date"].dt.day_of_week
        reindexed["month"] = reindexed["date"].dt.month
        reindexed["day_of_year"] = reindexed["date"].dt.day_of_year
        reindexed["is_weekend"] = (reindexed["day_of_week"] >= 5).astype(int)
        reindexed["sin_doy"] = np.sin(2.0 * np.pi * reindexed["day_of_year"] / 365.25)
        reindexed["cos_doy"] = np.cos(2.0 * np.pi * reindexed["day_of_year"] / 365.25)

        cleaned = reindexed.dropna(subset=["lag_1", "lag_7", "lag_14"]).copy()
        processed_frames.append(cleaned)

    if not processed_frames:
        return pd.DataFrame()
    combined = pd.concat(processed_frames, ignore_index=True)
    return combined.sort_values(["date", "medicine_sku", "warehouse_code"]).reset_index(drop=True)


def chronological_train_test_split(
    df: pd.DataFrame,
    test_ratio: float = 0.2,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split preprocessed demand records chronologically without shuffling to prevent leakage."""
    if not 0.05 <= test_ratio <= 0.5:
        raise ValueError("test_ratio must be between 0.05 and 0.50.")
    unique_dates = np.sort(df["date"].unique())
    if len(unique_dates) < 5:
        raise ValueError("At least 5 unique dates are required for chronological splitting.")

    split_idx = max(1, min(len(unique_dates) - 1, int(len(unique_dates) * (1.0 - test_ratio))))
    cutoff_date = unique_dates[split_idx]
    train_df = df[df["date"] < cutoff_date].copy().reset_index(drop=True)
    test_df = df[df["date"] >= cutoff_date].copy().reset_index(drop=True)
    return train_df, test_df
