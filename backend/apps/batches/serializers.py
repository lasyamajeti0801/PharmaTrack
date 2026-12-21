"""Serializers for pharmaceutical batch registration and traceability."""

from __future__ import annotations

from datetime import date

from rest_framework import serializers

from apps.core.validators import validate_clean_code, validate_no_html_tags
from apps.inventory.models import Warehouse
from apps.products.models import Medicine

from .models import DamagedStockReport, ExpiryAlertConfig, MedicineBatch, MedicineRecall


class ExpiryAlertConfigSerializer(serializers.ModelSerializer):
    """Serializer for configurable category/global expiry alert thresholds."""

    category_code = serializers.CharField(source="category.code", read_only=True, default="")

    class Meta:
        model = ExpiryAlertConfig
        fields = (
            "id",
            "name",
            "category",
            "category_code",
            "warning_days",
            "critical_days",
            "notify_role",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs: dict) -> dict:
        warn = attrs.get("warning_days", getattr(self.instance, "warning_days", 60))
        crit = attrs.get("critical_days", getattr(self.instance, "critical_days", 15))
        if crit > warn:
            raise serializers.ValidationError(
                {"critical_days": "Critical days cannot exceed warning days."}
            )
        return attrs


class MedicineBatchSerializer(serializers.ModelSerializer):
    """Read/write serializer for MedicineBatch records with safety validations."""

    medicine_sku = serializers.CharField(source="medicine.sku", read_only=True)
    medicine_name = serializers.CharField(source="medicine.brand_name", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    location_code = serializers.CharField(source="location.code", read_only=True, default="")
    days_until_expiry = serializers.SerializerMethodField()
    shelf_life_days = serializers.IntegerField(read_only=True)
    remaining_shelf_life_pct = serializers.FloatField(read_only=True)

    class Meta:
        model = MedicineBatch
        fields = (
            "id",
            "batch_number",
            "medicine",
            "medicine_sku",
            "medicine_name",
            "warehouse",
            "warehouse_code",
            "location",
            "location_code",
            "manufacturing_date",
            "expiry_date",
            "days_until_expiry",
            "shelf_life_days",
            "remaining_shelf_life_pct",
            "initial_quantity",
            "quantity_remaining",
            "status",
            "certificate_of_analysis",
            "quarantine_reason",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "quantity_remaining",
            "status",
            "quarantine_reason",
            "created_at",
            "updated_at",
        )

    def get_days_until_expiry(self, obj: MedicineBatch) -> int:
        return (obj.expiry_date - date.today()).days

    def validate_batch_number(self, value: str) -> str:
        return validate_clean_code(value, "batch_number").upper()

    def validate_certificate_of_analysis(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_initial_quantity(self, value: int) -> int:
        if value <= 0:
            raise serializers.ValidationError("Initial batch quantity must be at least 1.")
        return value

    def validate_manufacturing_date(self, value: date) -> date:
        if value > date.today():
            raise serializers.ValidationError("Manufacturing date cannot be in the future.")
        return value

    def validate(self, attrs: dict) -> dict:
        mfg = attrs.get("manufacturing_date", getattr(self.instance, "manufacturing_date", None))
        exp = attrs.get("expiry_date", getattr(self.instance, "expiry_date", None))
        medicine = attrs.get("medicine", getattr(self.instance, "medicine", None))
        warehouse = attrs.get("warehouse", getattr(self.instance, "warehouse", None))
        location = attrs.get("location", getattr(self.instance, "location", None))

        if mfg and exp and exp <= mfg:
            raise serializers.ValidationError(
                {"expiry_date": "Expiry date must be after manufacturing date."}
            )
        if self.instance is None and exp and exp <= date.today():
            raise serializers.ValidationError(
                {"expiry_date": "Cannot register an already-expired batch into active stock."}
            )
        if location and warehouse and location.warehouse_id != warehouse.id:
            raise serializers.ValidationError(
                {"location": "Location must belong to the selected warehouse."}
            )
        if (
            medicine
            and warehouse
            and medicine.cold_chain_required
            and not warehouse.supports_cold_chain
        ):
            raise serializers.ValidationError(
                {"warehouse": "Cold-chain medicine requires a cold-chain enabled warehouse."}
            )
        return attrs


class QuarantineBatchSerializer(serializers.Serializer):
    """Input payload for batch quarantine workflow."""

    reason = serializers.CharField(
        max_length=255,
        required=False,
        default="Quality control hold / expired quarantine",
    )

    def validate_reason(self, value: str) -> str:
        return validate_no_html_tags(value)


class FEFOAllocationSerializer(serializers.Serializer):
    """Input payload for First-Expiry-First-Out batch allocation."""

    medicine = serializers.PrimaryKeyRelatedField(
        queryset=Medicine.objects.filter(is_active=True)
    )
    warehouse = serializers.PrimaryKeyRelatedField(
        queryset=Warehouse.objects.filter(is_active=True)
    )
    quantity = serializers.IntegerField(min_value=1)
    reference_number = serializers.CharField(max_length=100, required=False, default="")
    reason = serializers.CharField(max_length=255, required=False, default="FEFO allocation")
    commit = serializers.BooleanField(required=False, default=True)

    def validate_reason(self, value: str) -> str:
        return validate_no_html_tags(value)


class MedicineRecallSerializer(serializers.ModelSerializer):
    """Serializer for creating and inspecting medicine batch recalls."""

    medicine_sku = serializers.CharField(source="medicine.sku", read_only=True)
    medicine_name = serializers.CharField(source="medicine.brand_name", read_only=True)
    affected_batch_numbers = serializers.SerializerMethodField()

    class Meta:
        model = MedicineRecall
        fields = (
            "id",
            "recall_number",
            "medicine",
            "medicine_sku",
            "medicine_name",
            "batches",
            "affected_batch_numbers",
            "severity",
            "status",
            "reason",
            "regulatory_authority",
            "initiated_by",
            "initiated_at",
            "completed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "status",
            "initiated_by",
            "initiated_at",
            "completed_at",
            "created_at",
            "updated_at",
        )

    def get_affected_batch_numbers(self, obj: MedicineRecall) -> list[str]:
        return list(obj.batches.values_list("batch_number", flat=True))

    def validate_recall_number(self, value: str) -> str:
        return validate_clean_code(value, "recall_number").upper()

    def validate_reason(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_regulatory_authority(self, value: str) -> str:
        return validate_no_html_tags(value)


class DamagedStockReportSerializer(serializers.ModelSerializer):
    """Serializer for reporting damaged pharmaceutical batch stock."""

    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)
    medicine_sku = serializers.CharField(source="batch.medicine.sku", read_only=True)
    medicine_name = serializers.CharField(source="batch.medicine.brand_name", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = DamagedStockReport
        fields = (
            "id",
            "report_number",
            "batch",
            "batch_number",
            "medicine_sku",
            "medicine_name",
            "warehouse",
            "warehouse_code",
            "quantity_damaged",
            "cause",
            "disposal_status",
            "notes",
            "reported_by",
            "disposed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "warehouse",
            "disposal_status",
            "reported_by",
            "disposed_at",
            "created_at",
            "updated_at",
        )

    def validate_report_number(self, value: str) -> str:
        return validate_clean_code(value, "report_number").upper()

    def validate_quantity_damaged(self, value: int) -> int:
        if value <= 0:
            raise serializers.ValidationError("Damaged quantity must be greater than zero.")
        return value

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)
