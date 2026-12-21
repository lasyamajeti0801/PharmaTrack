"""Analytics service wrappers integrating ml/ pipeline with Django ORM & datasets."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pandas as pd
from django.conf import settings
from django.db.models import Min, Sum
from ml.anomaly_detection import detect_transaction_anomalies
from ml.baseline import forecast_baseline_sku
from ml.evaluation import evaluate_models_for_sku
from ml.inventory_risk import (
    assess_overstock_risk,
    calculate_reorder_metrics,
    predict_shortage_risk,
)
from ml.preprocessing import (
    FEATURE_COLUMNS,
    chronological_train_test_split,
    generate_synthetic_demand_dataframe,
    preprocess_demand_series,
    save_synthetic_dataset,
)
from ml.xgboost_forecaster import forecast_xgboost_sku

from apps.accounts.models import RoleChoices
from apps.batches.models import BatchStatus, MedicineBatch
from apps.inventory.models import InventoryItem, StockTransaction, Warehouse, WarehouseLocation
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification
from apps.procurement.models import PurchaseOrderItem, PurchaseOrderStatus
from apps.products.models import Medicine

from .models import DemandForecast, TemperatureLog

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


def get_reorder_recommendations(horizon_days: int = 30) -> dict[str, Any]:
    """Generate dynamic reorder suggestions combining live inventory, POs, and ML demand."""
    raw_df, is_synthetic = load_or_generate_demand_df()
    available_skus = set(raw_df["medicine_sku"].unique().tolist())

    medicines = list(Medicine.objects.filter(is_active=True).order_by("sku"))
    inv_totals = {
        row["medicine_id"]: max(0, (row["on_hand"] or 0) - (row["reserved"] or 0))
        for row in InventoryItem.objects.values("medicine_id").annotate(
            on_hand=Sum("quantity_on_hand"),
            reserved=Sum("reserved_quantity"),
        )
    }
    on_order_totals = {
        row["medicine_id"]: max(0, (row["ordered"] or 0) - (row["received"] or 0))
        for row in PurchaseOrderItem.objects.filter(
            purchase_order__status__in=[
                PurchaseOrderStatus.APPROVED,
                PurchaseOrderStatus.ORDERED,
                PurchaseOrderStatus.PARTIALLY_RECEIVED,
            ]
        )
        .values("medicine_id")
        .annotate(ordered=Sum("quantity_ordered"), received=Sum("quantity_received"))
    }

    recommendations: list[dict[str, Any]] = []
    for med in medicines:
        avail = inv_totals.get(med.id, 0)
        on_order = on_order_totals.get(med.id, 0)
        if med.sku in available_skus:
            fc = forecast_xgboost_sku(raw_df, med.sku, horizon_days=horizon_days)
            daily_avg = float(fc["predicted_daily_avg"])
            total_pred = float(fc["predicted_total_demand"])
            rmse = float(fc["holdout_rmse"])
        else:
            daily_avg = max(1.0, float(med.reorder_level) / 14.0)
            total_pred = daily_avg * horizon_days
            rmse = max(1.0, daily_avg * 0.25)

        rec = calculate_reorder_metrics(
            medicine_sku=med.sku,
            medicine_name=med.brand_name,
            current_available=avail,
            on_order_quantity=on_order,
            predicted_daily_avg=daily_avg,
            predicted_horizon_total=total_pred,
            holdout_rmse=rmse,
            lead_time_days=7,
        )
        recommendations.append(rec)

    recommendations.sort(key=lambda r: r["recommended_reorder_quantity"], reverse=True)
    return {
        "is_synthetic_dataset": is_synthetic,
        "horizon_days": horizon_days,
        "recommendations": recommendations,
    }


def get_shortage_predictions(horizon_days: int = 30) -> dict[str, Any]:
    """Identify SKUs facing stockout risks across warehouses over the forecast window."""
    recs_payload = get_reorder_recommendations(horizon_days=horizon_days)
    predictions: list[dict[str, Any]] = []
    for rec in recs_payload["recommendations"]:
        predictions.append(
            predict_shortage_risk(
                medicine_sku=rec["medicine_sku"],
                medicine_name=rec["medicine_name"],
                current_available=rec["current_available"],
                on_order_quantity=rec["on_order_quantity"],
                predicted_daily_avg=rec["predicted_daily_avg"],
                horizon_days=horizon_days,
                lead_time_days=rec["lead_time_days"],
            )
        )
    predictions.sort(key=lambda item: item["days_of_cover"])
    return {
        "is_synthetic_dataset": recs_payload["is_synthetic_dataset"],
        "horizon_days": horizon_days,
        "critical_count": sum(1 for p in predictions if p["risk_level"] == "critical"),
        "shortage_predictions": predictions,
    }


def get_overstock_risks(max_cover_days: int = 90) -> dict[str, Any]:
    """Identify excess stock tying up working capital or facing pre-consumption expiry."""
    recs_payload = get_reorder_recommendations(horizon_days=30)
    today = date.today()
    med_prices = {m.sku: float(m.unit_price) for m in Medicine.objects.filter(is_active=True)}
    earliest_expiries = {
        row["medicine__sku"]: (row["min_expiry"] - today).days
        for row in MedicineBatch.objects.filter(
            status=BatchStatus.ACTIVE,
            quantity_remaining__gt=0,
            expiry_date__gt=today,
        )
        .values("medicine__sku")
        .annotate(min_expiry=Min("expiry_date"))
    }

    assessments: list[dict[str, Any]] = []
    for rec in recs_payload["recommendations"]:
        sku = rec["medicine_sku"]
        assessments.append(
            assess_overstock_risk(
                medicine_sku=sku,
                medicine_name=rec["medicine_name"],
                current_available=rec["current_available"],
                predicted_daily_avg=rec["predicted_daily_avg"],
                unit_price=med_prices.get(sku, 10.0),
                max_cover_days=max_cover_days,
                earliest_expiry_days=earliest_expiries.get(sku),
            )
        )
    assessments.sort(key=lambda item: item["excess_units"], reverse=True)
    return {
        "is_synthetic_dataset": recs_payload["is_synthetic_dataset"],
        "max_cover_days": max_cover_days,
        "at_risk_count": sum(1 for a in assessments if a["risk_level"] != "none"),
        "overstock_risks": assessments,
    }


def scan_inventory_anomalies() -> dict[str, Any]:
    """Run statistical anomaly detection across StockTransaction ledger or synthetic fallback."""
    txns = list(
        StockTransaction.objects.select_related("medicine", "warehouse")
        .order_by("-created_at")[:500]
    )
    if len(txns) >= 5:
        records = [
            {
                "reference": t.reference_number or str(t.id)[:8],
                "medicine_sku": t.medicine.sku,
                "warehouse_code": t.warehouse.code,
                "transaction_type": t.transaction_type,
                "quantity_delta": t.quantity_delta,
                "quantity_abs": abs(t.quantity_delta),
                "timestamp": t.created_at.isoformat(),
            }
            for t in txns
        ]
        result = detect_transaction_anomalies(records)
        result["source"] = "live_stock_transactions"
        return result

    raw_df, _ = load_or_generate_demand_df()
    sub = raw_df.tail(120)
    records = [
        {
            "reference": f"SYN-{idx}",
            "medicine_sku": str(row["medicine_sku"]),
            "warehouse_code": str(row["warehouse_code"]),
            "transaction_type": "synthetic_demand",
            "quantity_delta": -int(row["quantity_demanded"]),
            "quantity_abs": abs(int(row["quantity_demanded"])),
            "timestamp": str(row["date"]),
        }
        for idx, row in sub.iterrows()
    ]
    result = detect_transaction_anomalies(records)
    result["source"] = "synthetic_demand_fallback"
    return result


def record_temperature_reading(
    *,
    warehouse: Warehouse,
    location: WarehouseLocation | None = None,
    sensor_id: str,
    temperature_celsius: Decimal,
    humidity_pct: Decimal | None = None,
    min_threshold_c: Decimal = Decimal("2.00"),
    max_threshold_c: Decimal = Decimal("8.00"),
    notes: str = "",
) -> TemperatureLog:
    """Persist a cold-chain temperature log and issue excursion alerts when out of range."""
    normalized_sensor = sensor_id.strip().upper()
    log = TemperatureLog.objects.create(
        warehouse=warehouse,
        location=location,
        sensor_id=normalized_sensor,
        temperature_celsius=temperature_celsius,
        humidity_pct=humidity_pct,
        min_threshold_c=min_threshold_c,
        max_threshold_c=max_threshold_c,
        notes=notes,
    )
    if log.is_excursion:
        for role in (RoleChoices.WAREHOUSE_MANAGER, RoleChoices.QC_OFFICER):
            emit_notification(
                title=f"Cold-Chain Excursion: {warehouse.code} ({normalized_sensor})",
                message=(
                    f"Sensor {normalized_sensor} in {warehouse.name} recorded "
                    f"{log.temperature_celsius}°C (allowed {log.min_threshold_c}°C to "
                    f"{log.max_threshold_c}°C)."
                ),
                category=NotificationCategory.COLD_CHAIN,
                severity=NotificationSeverity.CRITICAL,
                target_role=role,
                reference_key=f"temp-excursion:{log.id}:{role}",
                metadata={
                    "temperature_log_id": str(log.id),
                    "warehouse_id": str(warehouse.id),
                    "sensor_id": normalized_sensor,
                    "temperature_celsius": str(log.temperature_celsius),
                },
            )
    return log


__all__ = [
    "generate_synthetic_demand_dataframe",
    "get_overstock_risks",
    "get_reorder_recommendations",
    "get_shortage_predictions",
    "load_or_generate_demand_df",
    "record_temperature_reading",
    "run_baseline_forecast",
    "run_forecast_evaluation",
    "run_preprocessing_summary",
    "run_xgboost_forecast",
    "scan_inventory_anomalies",
]
