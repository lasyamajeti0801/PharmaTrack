"""Models for persisted demand forecasts and cold-chain temperature telemetry."""

from __future__ import annotations

from decimal import Decimal

from django.db import models
from django.utils import timezone

from apps.core.models import UUIDTimeStampedModel
from apps.inventory.models import Warehouse, WarehouseLocation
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


class TemperatureLog(UUIDTimeStampedModel):
    """Cold-chain sensor telemetry and temperature excursion log for storage zones."""

    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        related_name="temperature_logs",
    )
    location = models.ForeignKey(
        WarehouseLocation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="temperature_logs",
    )
    sensor_id = models.CharField(max_length=64, db_index=True)
    temperature_celsius = models.DecimalField(max_digits=5, decimal_places=2)
    humidity_pct = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    min_threshold_c = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("2.00")
    )
    max_threshold_c = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("8.00")
    )
    is_excursion = models.BooleanField(default=False, db_index=True)
    recorded_at = models.DateTimeField(default=timezone.now, db_index=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-recorded_at"]
        indexes = [
            models.Index(fields=["warehouse", "is_excursion", "recorded_at"]),
        ]

    def save(self, *args: object, **kwargs: object) -> None:
        self.is_excursion = (
            self.temperature_celsius < self.min_threshold_c
            or self.temperature_celsius > self.max_threshold_c
        )
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        flag = "EXCURSION" if self.is_excursion else "OK"
        return f"{self.sensor_id} @ {self.warehouse.code}: {self.temperature_celsius}C ({flag})"
