"""Admin registrations for orders and distribution models."""

from django.contrib import admin

from .models import (
    DeliveryCheckpoint,
    Distributor,
    OrderReturn,
    PharmacyCustomer,
    ProofOfDelivery,
    SalesOrder,
    SalesOrderItem,
    Shipment,
)


@admin.register(PharmacyCustomer)
class PharmacyCustomerAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "customer_type",
        "pharmacy_license",
        "credit_limit",
        "is_verified",
        "is_active",
    )
    list_filter = ("customer_type", "is_verified", "is_active")
    search_fields = ("code", "name", "pharmacy_license", "email")


class SalesOrderItemInline(admin.TabularInline):
    model = SalesOrderItem
    extra = 0


@admin.register(SalesOrder)
class SalesOrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "customer", "warehouse", "status", "total_amount", "created_at")
    list_filter = ("status", "warehouse")
    search_fields = ("order_number", "customer__code")
    inlines = [SalesOrderItemInline]


class DeliveryCheckpointInline(admin.TabularInline):
    model = DeliveryCheckpoint
    extra = 0


@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = (
        "shipment_number",
        "sales_order",
        "warehouse",
        "carrier_name",
        "status",
        "dispatched_at",
    )
    list_filter = ("status", "warehouse", "cold_chain_container")
    search_fields = ("shipment_number", "tracking_number", "sales_order__order_number")
    inlines = [DeliveryCheckpointInline]


@admin.register(Distributor)
class DistributorAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "license_number",
        "coverage_region",
        "supports_cold_chain",
        "fleet_size",
        "is_active",
    )
    list_filter = ("supports_cold_chain", "is_active")
    search_fields = ("code", "name", "license_number", "coverage_region")


@admin.register(OrderReturn)
class OrderReturnAdmin(admin.ModelAdmin):
    list_display = (
        "return_number",
        "sales_order",
        "batch",
        "quantity_returned",
        "condition",
        "status",
        "restocked",
    )
    list_filter = ("condition", "status", "restocked")
    search_fields = ("return_number", "sales_order__order_number", "batch__batch_number")


@admin.register(ProofOfDelivery)
class ProofOfDeliveryAdmin(admin.ModelAdmin):
    list_display = (
        "shipment",
        "recipient_name",
        "package_intact",
        "temperature_verified",
        "delivered_at",
    )
    list_filter = ("package_intact", "temperature_verified")
    search_fields = ("shipment__shipment_number", "recipient_name")
