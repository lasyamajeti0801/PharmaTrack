"""Serializers for warehouse and inventory management."""

from __future__ import annotations

from rest_framework import serializers

from apps.core.validators import validate_clean_code, validate_no_html_tags
from apps.products.models import Medicine, StorageCondition

from .models import InventoryItem, StockTransaction, Warehouse, WarehouseLocation


class WarehouseSerializer(serializers.ModelSerializer):
    """Serializer for licensed pharmaceutical warehouses."""

    manager_name = serializers.CharField(source="manager.full_name", read_only=True, default="")
    location_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Warehouse
        fields = (
            "id",
            "code",
            "name",
            "address",
            "city",
            "state",
            "country",
            "manager",
            "manager_name",
            "supports_cold_chain",
            "capacity_units",
            "is_active",
            "location_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at", "location_count")

    def validate_code(self, value: str) -> str:
        return validate_clean_code(value, "code").upper()

    def validate_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_address(self, value: str) -> str:
        return validate_no_html_tags(value)


class WarehouseLocationSerializer(serializers.ModelSerializer):
    """Serializer for warehouse zones, aisles, and quarantine bins."""

    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True)

    class Meta:
        model = WarehouseLocation
        fields = (
            "id",
            "warehouse",
            "warehouse_code",
            "warehouse_name",
            "code",
            "zone_name",
            "storage_condition",
            "max_capacity",
            "is_quarantine_zone",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_code(self, value: str) -> str:
        return validate_clean_code(value, "code").upper()

    def validate_zone_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate(self, attrs: dict) -> dict:
        warehouse = attrs.get("warehouse", getattr(self.instance, "warehouse", None))
        storage = attrs.get(
            "storage_condition",
            getattr(self.instance, "storage_condition", StorageCondition.AMBIENT),
        )
        if (
            warehouse is not None
            and storage in {StorageCondition.REFRIGERATED, StorageCondition.FROZEN}
            and not warehouse.supports_cold_chain
        ):
            raise serializers.ValidationError(
                {
                    "storage_condition": (
                        "Cold-chain storage locations require a cold-chain enabled warehouse."
                    )
                }
            )
        return attrs


class InventoryItemSerializer(serializers.ModelSerializer):
    """Serializer for current warehouse medicine stock balances."""

    medicine_sku = serializers.CharField(source="medicine.sku", read_only=True)
    medicine_name = serializers.CharField(source="medicine.brand_name", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    location_code = serializers.CharField(source="location.code", read_only=True, default="")
    available_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = InventoryItem
        fields = (
            "id",
            "medicine",
            "medicine_sku",
            "medicine_name",
            "warehouse",
            "warehouse_code",
            "location",
            "location_code",
            "quantity_on_hand",
            "reserved_quantity",
            "available_quantity",
            "reorder_threshold",
            "updated_at",
        )
        read_only_fields = fields


class StockTransactionSerializer(serializers.ModelSerializer):
    """Serializer for immutable stock movement ledger entries."""

    medicine_sku = serializers.CharField(source="medicine.sku", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = StockTransaction
        fields = (
            "id",
            "inventory_item",
            "medicine",
            "medicine_sku",
            "warehouse",
            "warehouse_code",
            "transaction_type",
            "quantity_delta",
            "balance_after",
            "reference_number",
            "idempotency_key",
            "reason",
            "performed_by",
            "created_at",
        )
        read_only_fields = fields


class StockEntrySerializer(serializers.Serializer):
    """Input serializer for transactional stock entry operations."""

    medicine = serializers.PrimaryKeyRelatedField(queryset=Medicine.objects.all())
    warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all())
    location = serializers.PrimaryKeyRelatedField(
        queryset=WarehouseLocation.objects.all(), required=False, allow_null=True
    )
    quantity = serializers.IntegerField(min_value=1)
    reference_number = serializers.CharField(max_length=100, required=False, default="")
    idempotency_key = serializers.CharField(
        max_length=128, required=False, allow_null=True, allow_blank=True
    )
    reason = serializers.CharField(max_length=255, required=False, default="Stock receipt")

    def validate_reason(self, value: str) -> str:
        return validate_no_html_tags(value)


class StockRemovalSerializer(StockEntrySerializer):
    """Input serializer for transactional stock removal operations."""

    reason = serializers.CharField(max_length=255, required=False, default="Stock dispatch")


class StockTransferSerializer(serializers.Serializer):
    """Input serializer for inter-warehouse stock transfer operations."""

    medicine = serializers.PrimaryKeyRelatedField(queryset=Medicine.objects.all())
    source_warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all())
    source_location = serializers.PrimaryKeyRelatedField(
        queryset=WarehouseLocation.objects.all(), required=False, allow_null=True
    )
    destination_warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all())
    destination_location = serializers.PrimaryKeyRelatedField(
        queryset=WarehouseLocation.objects.all(), required=False, allow_null=True
    )
    quantity = serializers.IntegerField(min_value=1)
    reference_number = serializers.CharField(max_length=100, required=False, default="")
    idempotency_key = serializers.CharField(
        max_length=120, required=False, allow_null=True, allow_blank=True
    )
    reason = serializers.CharField(
        max_length=255, required=False, default="Inter-warehouse stock transfer"
    )

    def validate_reason(self, value: str) -> str:
        return validate_no_html_tags(value)


class StockAdjustmentSerializer(serializers.Serializer):
    """Input serializer for audited inventory reconciliation adjustments."""

    medicine = serializers.PrimaryKeyRelatedField(queryset=Medicine.objects.all())
    warehouse = serializers.PrimaryKeyRelatedField(queryset=Warehouse.objects.all())
    location = serializers.PrimaryKeyRelatedField(
        queryset=WarehouseLocation.objects.all(), required=False, allow_null=True
    )
    quantity_delta = serializers.IntegerField()
    reason = serializers.CharField(max_length=255)
    reference_number = serializers.CharField(max_length=100, required=False, default="")
    idempotency_key = serializers.CharField(
        max_length=128, required=False, allow_null=True, allow_blank=True
    )

    def validate_quantity_delta(self, value: int) -> int:
        if value == 0:
            raise serializers.ValidationError("Adjustment delta must be non-zero.")
        return value

    def validate_reason(self, value: str) -> str:
        return validate_no_html_tags(value)
