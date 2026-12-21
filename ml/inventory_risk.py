"""Inventory optimization analytics: reorder points, shortages, and overstock risk."""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any


def calculate_reorder_metrics(
    *,
    medicine_sku: str,
    medicine_name: str,
    current_available: int,
    on_order_quantity: int,
    predicted_daily_avg: float,
    predicted_horizon_total: float,
    holdout_rmse: float,
    lead_time_days: int = 7,
    service_level_z: float = 1.65,
) -> dict[str, Any]:
    """Compute safety stock, dynamic reorder point, and recommended order quantity."""
    eff_lead = max(1, lead_time_days)
    safety_stock = math.ceil(service_level_z * max(1.0, holdout_rmse) * math.sqrt(eff_lead))
    reorder_point = math.ceil((predicted_daily_avg * eff_lead) + safety_stock)
    net_position = current_available + on_order_quantity
    target_stock = math.ceil(predicted_horizon_total + safety_stock)

    recommended_qty = max(0, target_stock - net_position) if net_position <= reorder_point else 0
    if current_available <= safety_stock and recommended_qty > 0:
        priority = "urgent"
    elif recommended_qty > 0:
        priority = "recommended"
    else:
        priority = "healthy"

    return {
        "medicine_sku": medicine_sku,
        "medicine_name": medicine_name,
        "current_available": current_available,
        "on_order_quantity": on_order_quantity,
        "predicted_daily_avg": round(predicted_daily_avg, 2),
        "lead_time_days": eff_lead,
        "safety_stock": safety_stock,
        "reorder_point": reorder_point,
        "recommended_reorder_quantity": recommended_qty,
        "priority": priority,
    }


def predict_shortage_risk(
    *,
    medicine_sku: str,
    medicine_name: str,
    current_available: int,
    on_order_quantity: int,
    predicted_daily_avg: float,
    horizon_days: int = 30,
    lead_time_days: int = 7,
) -> dict[str, Any]:
    """Estimate days of stock cover, projected stockout date, and shortage severity."""
    daily_rate = max(0.01, predicted_daily_avg)
    days_of_cover = round(current_available / daily_rate, 1)
    effective_cover = round((current_available + on_order_quantity) / daily_rate, 1)
    projected_stockout_date = (date.today() + timedelta(days=int(days_of_cover))).isoformat()

    projected_demand = round(daily_rate * horizon_days, 2)
    shortfall_units = max(0, math.ceil(projected_demand - current_available - on_order_quantity))

    if days_of_cover <= lead_time_days:
        risk_level = "critical"
    elif days_of_cover <= max(14.0, horizon_days * 0.5):
        risk_level = "high"
    elif days_of_cover <= horizon_days:
        risk_level = "moderate"
    else:
        risk_level = "low"

    return {
        "medicine_sku": medicine_sku,
        "medicine_name": medicine_name,
        "current_available": current_available,
        "on_order_quantity": on_order_quantity,
        "predicted_daily_avg": round(daily_rate, 2),
        "days_of_cover": days_of_cover,
        "effective_days_of_cover": effective_cover,
        "projected_stockout_date": projected_stockout_date,
        "shortfall_units": shortfall_units,
        "risk_level": risk_level,
    }
