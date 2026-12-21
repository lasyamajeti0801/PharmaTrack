"""Admin registrations for AI analytics models."""

from django.contrib import admin

from .models import DemandForecast, TemperatureLog


@admin.register(DemandForecast)
class DemandForecastAdmin(admin.ModelAdmin):
    list_display = (
        "medicine",
        "warehouse",
        "model_name",
        "forecast_horizon_days",
        "predicted_total_demand",
        "is_synthetic_data",
        "created_at",
    )
    list_filter = ("model_name", "is_synthetic_data")
    search_fields = ("medicine__sku", "medicine__brand_name")


@admin.register(TemperatureLog)
class TemperatureLogAdmin(admin.ModelAdmin):
    list_display = (
        "sensor_id",
        "warehouse",
        "temperature_celsius",
        "min_threshold_c",
        "max_threshold_c",
        "is_excursion",
        "recorded_at",
    )
    list_filter = ("is_excursion", "warehouse")
    search_fields = ("sensor_id", "warehouse__code")
