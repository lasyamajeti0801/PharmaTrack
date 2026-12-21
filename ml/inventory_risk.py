"""Inventory optimization analytics: reorder points, shortages, and overstock risk."""

from __future__ import annotations

import math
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
