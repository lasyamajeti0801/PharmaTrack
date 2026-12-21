"""Serializers for pharmacy customers, sales orders, and distribution."""

from __future__ import annotations

from django.db import transaction
from rest_framework import serializers

from apps.core.validators import validate_clean_code, validate_no_html_tags

from .models import (
    DeliveryCheckpoint,
    Distributor,
    OrderReturn,
    PharmacyCustomer,
    ProofOfDelivery,
    SalesOrder,
    SalesOrderItem,
    Shipment,
    ShipmentStatus,
)


class PharmacyCustomerSerializer(serializers.ModelSerializer):
    """Serializer for licensed B2B pharmacy customers."""

    class Meta:
        model = PharmacyCustomer
        fields = (
            "id",
            "code",
            "name",
            "customer_type",
            "pharmacy_license",
            "contact_person",
            "email",
            "phone",
            "address",
            "city",
            "state",
            "country",
            "credit_limit",
            "payment_terms_days",
            "is_verified",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "is_verified", "created_at", "updated_at")

    def validate_code(self, value: str) -> str:
        return validate_clean_code(value, "code").upper()

    def validate_pharmacy_license(self, value: str) -> str:
        return validate_clean_code(value, "pharmacy_license").upper()

    def validate_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_contact_person(self, value: str) -> str:
        return validate_no_html_tags(value)


class SalesOrderItemSerializer(serializers.ModelSerializer):
    """Line item serializer for pharmaceutical sales orders."""

    medicine_sku = serializers.CharField(source="medicine.sku", read_only=True)
    medicine_name = serializers.CharField(source="medicine.brand_name", read_only=True)
    unit_price = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True
    )
    line_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = SalesOrderItem
        fields = (
            "id",
            "medicine",
            "medicine_sku",
            "medicine_name",
            "quantity_ordered",
            "quantity_reserved",
            "unit_price",
            "line_total",
        )
        read_only_fields = ("id", "quantity_reserved", "line_total")

    def validate_quantity_ordered(self, value: int) -> int:
        if value <= 0:
            raise serializers.ValidationError("Quantity ordered must be positive.")
        return value


class SalesOrderSerializer(serializers.ModelSerializer):
    """Nested SalesOrder serializer enforcing verified customers and line integrity."""

    items = SalesOrderItemSerializer(many=True)
    customer_code = serializers.CharField(source="customer.code", read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = SalesOrder
        fields = (
            "id",
            "order_number",
            "customer",
            "customer_code",
            "customer_name",
            "warehouse",
            "warehouse_code",
            "status",
            "requested_delivery_date",
            "total_amount",
            "created_by",
            "approved_by",
            "notes",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "status",
            "total_amount",
            "created_by",
            "approved_by",
            "created_at",
            "updated_at",
        )

    def validate_order_number(self, value: str) -> str:
        return validate_clean_code(value, "order_number").upper()

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_customer(self, customer: PharmacyCustomer) -> PharmacyCustomer:
        if not customer.is_active or not customer.is_verified:
            raise serializers.ValidationError(
                "Sales orders require an active, license-verified pharmacy customer."
            )
        return customer

    def validate_items(self, items: list[dict]) -> list[dict]:
        if not items:
            raise serializers.ValidationError("At least one sales order line item is required.")
        seen: set = set()
        for item in items:
            med = item["medicine"]
            if not med.is_active:
                raise serializers.ValidationError(
                    f"Medicine {med.sku} is inactive and cannot be ordered."
                )
            if med.id in seen:
                raise serializers.ValidationError("Duplicate medicine in sales order items.")
            seen.add(med.id)
        return items

    @transaction.atomic
    def create(self, validated_data: dict) -> SalesOrder:
        items_data = validated_data.pop("items")
        order = SalesOrder.objects.create(**validated_data)
        for item_data in items_data:
            unit_price = item_data.get("unit_price") or item_data["medicine"].unit_price
            SalesOrderItem.objects.create(
                sales_order=order,
                medicine=item_data["medicine"],
                quantity_ordered=item_data["quantity_ordered"],
                unit_price=unit_price,
            )
        order.recalculate_total()
        return order


class DistributorSerializer(serializers.ModelSerializer):
    """Serializer for authorized pharmaceutical logistics distributors."""

    class Meta:
        model = Distributor
        fields = (
            "id",
            "code",
            "name",
            "license_number",
            "contact_person",
            "email",
            "phone",
            "coverage_region",
            "supports_cold_chain",
            "fleet_size",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_code(self, value: str) -> str:
        return validate_clean_code(value, "code").upper()

    def validate_license_number(self, value: str) -> str:
        return validate_clean_code(value, "license_number").upper()

    def validate_name(self, value: str) -> str:
        return validate_no_html_tags(value)


class ShipmentSerializer(serializers.ModelSerializer):
    """Serializer for outbound shipments linked to approved/reserved SalesOrders."""

    order_number = serializers.CharField(source="sales_order.order_number", read_only=True)
    customer_name = serializers.CharField(source="sales_order.customer.name", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    distributor_code = serializers.CharField(
        source="distributor.code", read_only=True, default=""
    )

    class Meta:
        model = Shipment
        fields = (
            "id",
            "shipment_number",
            "sales_order",
            "order_number",
            "customer_name",
            "warehouse",
            "warehouse_code",
            "distributor",
            "distributor_code",
            "carrier_name",
            "tracking_number",
            "status",
            "cold_chain_container",
            "dispatched_by",
            "dispatched_at",
            "estimated_arrival",
            "delivered_at",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "warehouse",
            "status",
            "dispatched_by",
            "dispatched_at",
            "delivered_at",
            "created_at",
            "updated_at",
        )

    def validate_shipment_number(self, value: str) -> str:
        return validate_clean_code(value, "shipment_number").upper()

    def validate_carrier_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)


class DeliveryCheckpointSerializer(serializers.ModelSerializer):
    """Serializer for timestamped shipment tracking checkpoints."""

    class Meta:
        model = DeliveryCheckpoint
        fields = (
            "id",
            "status",
            "location_name",
            "temperature_celsius",
            "notes",
            "recorded_by",
            "created_at",
        )
        read_only_fields = ("id", "recorded_by", "created_at")


class UpdateDeliveryStatusSerializer(serializers.Serializer):
    """Input payload for advancing shipment delivery tracking status."""

    status = serializers.ChoiceField(choices=ShipmentStatus.choices)
    location_name = serializers.CharField(max_length=160)
    temperature_celsius = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, allow_null=True
    )
    notes = serializers.CharField(max_length=255, required=False, default="", allow_blank=True)

    def validate_location_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)


class OrderReturnSerializer(serializers.ModelSerializer):
    """Serializer for recording and inspecting customer order returns."""

    order_number = serializers.CharField(source="sales_order.order_number", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)

    class Meta:
        model = OrderReturn
        fields = (
            "id",
            "return_number",
            "sales_order",
            "order_number",
            "batch",
            "batch_number",
            "quantity_returned",
            "condition",
            "status",
            "restocked",
            "reason",
            "inspected_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "status",
            "restocked",
            "inspected_by",
            "created_at",
            "updated_at",
        )

    def validate_return_number(self, value: str) -> str:
        return validate_clean_code(value, "return_number").upper()

    def validate_reason(self, value: str) -> str:
        return validate_no_html_tags(value)


class ProofOfDeliverySerializer(serializers.ModelSerializer):
    """Serializer for tamper-evident electronic Proof of Delivery sign-off."""

    shipment_number = serializers.CharField(source="shipment.shipment_number", read_only=True)
    order_number = serializers.CharField(
        source="shipment.sales_order.order_number", read_only=True
    )

    class Meta:
        model = ProofOfDelivery
        fields = (
            "id",
            "shipment",
            "shipment_number",
            "order_number",
            "recipient_name",
            "recipient_title",
            "signature_hash",
            "package_intact",
            "temperature_verified",
            "delivered_at",
            "recorded_by",
            "notes",
            "created_at",
        )
        read_only_fields = (
            "id",
            "signature_hash",
            "delivered_at",
            "recorded_by",
            "created_at",
        )

    def validate_recipient_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_recipient_title(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)
