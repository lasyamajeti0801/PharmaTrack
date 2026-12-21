"""Models for persisted demand forecasts and cold-chain temperature telemetry."""

from __future__ import annotations

from django.db import models

from apps.core.models import UUIDTimeStampedModel
from apps.inventory.models import Warehouse
from apps.products.models import Medicine


class DemandForecast(UUIDTimeStampedModel):
    """Stored prediction output comparing baseline vs ML demand forecasts."""

    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.CASCADE,
        related_name="demand_forecasts",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="demand_forecasts",
    )
    model_name = models.CharField(max_length=64, db_index=True)
    forecast_horizon_days = models.PositiveIntegerField(default=30)
    predicted_daily_demand = models.FloatField()
    predicted_total_demand = models.FloatField()
    confidence_lower = models.FloatField(default=0.0)
    confidence_upper = models.FloatField(default=0.0)
    mae = models.FloatField(null=True, blank=True)
    rmse = models.FloatField(null=True, blank=True)
    is_synthetic_data = models.BooleanField(default=True)
    limitations_note = models.CharField(
        max_length=255,
        default="Synthetic or limited historical data; not for clinical prescribing decisions.",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.medicine.sku} [{self.model_name}]: {self.predicted_total_demand:.1f}"
