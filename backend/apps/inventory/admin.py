"""Django admin registrations for inventory models."""

from django.contrib import admin

from .models import InventoryItem, StockTransaction, Warehouse, WarehouseLocation


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "city", "country", "supports_cold_chain", "is_active")
    list_filter = ("supports_cold_chain", "is_active", "country")
    search_fields = ("code", "name", "city")


@admin.register(WarehouseLocation)
class WarehouseLocationAdmin(admin.ModelAdmin):
    list_display = ("warehouse", "code", "zone_name", "storage_condition", "is_quarantine_zone")
    list_filter = ("storage_condition", "is_quarantine_zone", "is_active")
    search_fields = ("code", "zone_name", "warehouse__code")


@admin.register(InventoryItem)
class InventoryItemAdmin(admin.ModelAdmin):
    list_display = (
        "medicine",
        "warehouse",
        "location",
        "quantity_on_hand",
        "reserved_quantity",
        "reorder_threshold",
    )
    list_filter = ("warehouse",)
    search_fields = ("medicine__sku", "medicine__brand_name", "warehouse__code")


@admin.register(StockTransaction)
class StockTransactionAdmin(admin.ModelAdmin):
    list_display = (
        "transaction_type",
        "medicine",
        "warehouse",
        "quantity_delta",
        "balance_after",
        "reference_number",
        "created_at",
    )
    list_filter = ("transaction_type", "warehouse")
    search_fields = ("medicine__sku", "reference_number", "idempotency_key")
