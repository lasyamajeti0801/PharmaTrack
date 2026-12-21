"""Admin registrations for AI analytics models."""

from django.contrib import admin

from .models import DemandForecast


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
