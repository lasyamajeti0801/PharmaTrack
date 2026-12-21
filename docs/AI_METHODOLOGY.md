# PharmaTrack AI Demand Forecasting & Anomaly Methodology

> **Important Scope Disclaimer:** PharmaTrack's machine learning pipelines support warehouse inventory optimization and supply-chain planning only. Outputs are **not** clinically validated and must **not** be used for medical prescriptions or patient care decisions.

## 1. Dataset & Chronological Split (Zero Data Leakage)
- When live historical transaction volume is insufficient for training, PharmaTrack loads a clearly flagged synthetic dataset (`datasets/synthetic_pharma_demand.csv`, `is_synthetic=True`) generated with weekday periodicity, annual seasonal harmonics, and controlled noise.
- Preprocessing (`ml/preprocessing.py`) builds strictly causal features per SKU:
  - Calendar & cyclical harmonics: `day_of_week`, `month`, `day_of_year`, `is_weekend`, `sin_doy`, `cos_doy`
  - Lagged demand & rolling stats: `lag_1`, `lag_7`, `lag_14`, `rolling_mean_7`, `rolling_std_7` (computed exclusively from past values via shifted series)
- Training vs. evaluation (`chronological_train_test_split`) uses an **80% / 20% strict chronological split with no random shuffling** to eliminate future data leakage.

## 2. Forecasting Models & Honest Evaluation
- **Statistical Baseline (`ml/baseline.py`):** Day-of-week normalized multiplicative factors applied to trailing 14-day mean demand.
- **XGBoost Regressor (`ml/xgboost_forecaster.py`):** Autoregressive multi-step forecasting (`horizon_days` 7–90) outputting widening 90% prediction intervals (`confidence_lower`, `confidence_upper`) scaled by residual standard error over horizon depth.
- **Chronological Evaluation (`ml/evaluation.py`):** Compares Baseline vs. XGBoost on identical chronological test windows across `MAE`, `RMSE`, `MAPE %`, and `R2`, explicitly reporting whichever model achieved lower holdout RMSE without inflating accuracy.

## 3. Inventory Optimization & Anomaly Detection
- **Dynamic Reorder Points (`ml/inventory_risk.py`):** Combines forecasted daily demand with safety stock (`1.65 * holdout_RMSE * sqrt(lead_time_days)`) and open Purchase Order quantities (`on_order_quantity`) to flag `urgent`, `recommended`, or `healthy` replenishment priorities.
- **Shortage & Overstock Detection:** Computes days-of-cover, projected stockout date, excess tied-up capital, and expiry-at-risk inventory.
- **Statistical Anomaly Detection (`ml/anomaly_detection.py`):** Scans `StockTransaction` magnitudes (or synthetic demand fallback) using both **Modified Z-Score via Median Absolute Deviation (MAD)** (`|Z| >= 3.0`) and **Scikit-learn `IsolationForest`** (`contamination=0.08`).
