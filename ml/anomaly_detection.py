"""Statistical & IsolationForest anomaly detection for inventory transactions and demand."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


def detect_transaction_anomalies(
    records: list[dict[str, Any]],
    z_threshold: float = 3.0,
) -> dict[str, Any]:
    """Detect abnormal inventory transaction magnitudes via MAD Z-score and IsolationForest."""
    if len(records) < 5:
        return {
            "method": "modified_zscore_mad_and_isolation_forest",
            "evaluated_count": len(records),
            "anomaly_count": 0,
            "anomalies": [],
            "note": "Minimum 5 transactions required for statistical baseline stability.",
        }

    df = pd.DataFrame(records)
    magnitudes = df["quantity_abs"].to_numpy(dtype=float)

    median = float(np.median(magnitudes))
    mad = float(np.median(np.abs(magnitudes - median)))
    # Fall back to standard deviation if MAD collapses to 0 on uniform series
    if mad > 0.0:
        modified_z = 0.6745 * (magnitudes - median) / mad
    else:
        std = float(np.std(magnitudes)) or 1.0
        modified_z = (magnitudes - median) / std

    iso = IsolationForest(contamination=0.08, random_state=42, n_estimators=100)
    iso_labels = iso.fit_predict(magnitudes.reshape(-1, 1))
    iso_scores = -iso.score_samples(magnitudes.reshape(-1, 1))

    anomalies: list[dict[str, Any]] = []
    for idx, row in enumerate(records):
        z_val = float(modified_z[idx])
        is_stat_outlier = abs(z_val) >= z_threshold
        is_iso_outlier = int(iso_labels[idx]) == -1 and abs(z_val) >= 2.0
        if is_stat_outlier or is_iso_outlier:
            anomalies.append(
                {
                    "reference": row.get("reference", ""),
                    "medicine_sku": row.get("medicine_sku", ""),
                    "warehouse_code": row.get("warehouse_code", ""),
                    "transaction_type": row.get("transaction_type", ""),
                    "quantity_delta": row.get("quantity_delta", 0),
                    "modified_z_score": round(z_val, 2),
                    "isolation_score": round(float(iso_scores[idx]), 4),
                    "severity": "critical" if abs(z_val) >= 4.5 else "warning",
                    "timestamp": str(row.get("timestamp", "")),
                }
            )

    anomalies.sort(key=lambda a: abs(a["modified_z_score"]), reverse=True)
    return {
        "method": "modified_zscore_mad_and_isolation_forest",
        "evaluated_count": len(records),
        "anomaly_count": len(anomalies),
        "anomalies": anomalies,
    }
