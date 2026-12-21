"""Serializers for supplier registration, approval, and procurement workflows."""

from __future__ import annotations

from datetime import date

from django.db import transaction
from rest_framework import serializers

from apps.core.validators import validate_clean_code, validate_no_html_tags

from .models import (
    GoodsReceipt,
    GoodsReceiptItem,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseRequisition,
    PurchaseRequisitionItem,
    Supplier,
    SupplierMedicine,
    SupplierPayment,
)


class SupplierMedicineSerializer(serializers.ModelSerializer):
    """Serializer for supplier medicine pricing and lead-time agreements."""

    supplier_code = serializers.CharField(source="supplier.code", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    medicine_sku = serializers.CharField(source="medicine.sku", read_only=True)
    medicine_name = serializers.CharField(source="medicine.brand_name", read_only=True)

    class Meta:
        model = SupplierMedicine
        fields = (
            "id",
            "supplier",
            "supplier_code",
            "supplier_name",
            "medicine",
            "medicine_sku",
            "medicine_name",
            "unit_cost",
            "minimum_order_quantity",
            "lead_time_days",
            "is_preferred",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class SupplierSerializer(serializers.ModelSerializer):
    """Read/write serializer for pharmaceutical supplier registration and compliance."""

    offering_count = serializers.IntegerField(source="catalog_items.count", read_only=True)

    class Meta:
        model = Supplier
        fields = (
            "id",
            "code",
            "name",
            "license_number",
            "tax_id",
            "contact_person",
            "email",
            "phone",
            "address",
            "city",
            "country",
            "payment_terms_days",
            "lead_time_days",
            "reliability_score",
            "is_approved",
            "is_active",
            "notes",
            "offering_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "is_approved", "reliability_score", "created_at", "updated_at")

    def validate_code(self, value: str) -> str:
        return validate_clean_code(value, "code").upper()

    def validate_license_number(self, value: str) -> str:
        return validate_clean_code(value, "license_number").upper()

    def validate_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_contact_person(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)


class PurchaseRequisitionItemSerializer(serializers.ModelSerializer):
    """Line item serializer for purchase requisitions."""

    medicine_sku = serializers.CharField(source="medicine.sku", read_only=True)
    medicine_name = serializers.CharField(source="medicine.brand_name", read_only=True)
    estimated_subtotal = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = PurchaseRequisitionItem
        fields = (
            "id",
            "medicine",
            "medicine_sku",
            "medicine_name",
            "quantity_requested",
            "estimated_unit_cost",
            "estimated_subtotal",
            "notes",
        )
        read_only_fields = ("id", "estimated_subtotal")


class PurchaseRequisitionSerializer(serializers.ModelSerializer):
    """Nested purchase requisition serializer supporting atomic item creation."""

    items = PurchaseRequisitionItemSerializer(many=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    total_estimated_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True
    )

    class Meta:
        model = PurchaseRequisition
        fields = (
            "id",
            "requisition_number",
            "warehouse",
            "warehouse_code",
            "requested_by",
            "approved_by",
            "status",
            "needed_by",
            "justification",
            "items",
            "total_estimated_cost",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "requested_by",
            "approved_by",
            "status",
            "total_estimated_cost",
            "created_at",
            "updated_at",
        )

    def validate_requisition_number(self, value: str) -> str:
        return validate_clean_code(value, "requisition_number").upper()

    def validate_justification(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_items(self, items: list[dict]) -> list[dict]:
        if not items:
            raise serializers.ValidationError("At least one requisition line item is required.")
        seen: set = set()
        for item in items:
            med_id = item["medicine"].id
            if med_id in seen:
                raise serializers.ValidationError("Duplicate medicine in requisition lines.")
            seen.add(med_id)
        return items

    @transaction.atomic
    def create(self, validated_data: dict) -> PurchaseRequisition:
        items_data = validated_data.pop("items")
        req = PurchaseRequisition.objects.create(**validated_data)
        for item_data in items_data:
            PurchaseRequisitionItem.objects.create(requisition=req, **item_data)
        return req


class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    """Line item serializer for purchase orders."""

    medicine_sku = serializers.CharField(source="medicine.sku", read_only=True)
    medicine_name = serializers.CharField(source="medicine.brand_name", read_only=True)
    line_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    remaining_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = PurchaseOrderItem
        fields = (
            "id",
            "medicine",
            "medicine_sku",
            "medicine_name",
            "quantity_ordered",
            "quantity_received",
            "remaining_quantity",
            "unit_cost",
            "line_total",
        )
        read_only_fields = ("id", "quantity_received", "remaining_quantity", "line_total")


class PurchaseOrderSerializer(serializers.ModelSerializer):
    """Nested purchase order serializer validating supplier approval & calculating totals."""

    items = PurchaseOrderItemSerializer(many=True)
    supplier_code = serializers.CharField(source="supplier.code", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = PurchaseOrder
        fields = (
            "id",
            "po_number",
            "supplier",
            "supplier_code",
            "supplier_name",
            "warehouse",
            "warehouse_code",
            "requisition",
            "status",
            "expected_delivery_date",
            "total_amount",
            "created_by",
            "approved_by",
            "approved_at",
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
            "approved_at",
            "created_at",
            "updated_at",
        )

    def validate_po_number(self, value: str) -> str:
        return validate_clean_code(value, "po_number").upper()

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_supplier(self, supplier: Supplier) -> Supplier:
        if not supplier.is_active or not supplier.is_approved:
            raise serializers.ValidationError(
                "Purchase orders can only be issued to active, approved suppliers."
            )
        return supplier

    def validate_items(self, items: list[dict]) -> list[dict]:
        if not items:
            raise serializers.ValidationError("At least one PO line item is required.")
        seen: set = set()
        for item in items:
            med_id = item["medicine"].id
            if med_id in seen:
                raise serializers.ValidationError("Duplicate medicine in PO line items.")
            seen.add(med_id)
        return items

    @transaction.atomic
    def create(self, validated_data: dict) -> PurchaseOrder:
        items_data = validated_data.pop("items")
        po = PurchaseOrder.objects.create(**validated_data)
        for item_data in items_data:
            PurchaseOrderItem.objects.create(purchase_order=po, **item_data)
        po.recalculate_total()
        return po


class GeneratePOFromRequisitionSerializer(serializers.Serializer):
    """Input payload to convert an approved PurchaseRequisition into a PurchaseOrder."""

    requisition = serializers.PrimaryKeyRelatedField(queryset=PurchaseRequisition.objects.all())
    supplier = serializers.PrimaryKeyRelatedField(
        queryset=Supplier.objects.filter(is_active=True, is_approved=True)
    )
    po_number = serializers.CharField(max_length=64)
    expected_delivery_date = serializers.DateField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, default="", allow_blank=True)

    def validate_po_number(self, value: str) -> str:
        return validate_clean_code(value, "po_number").upper()

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)


class GoodsReceiptItemSerializer(serializers.ModelSerializer):
    """Input/output serializer for incoming Goods Receipt batch lines."""

    medicine_sku = serializers.CharField(source="po_item.medicine.sku", read_only=True)
    batch_id = serializers.UUIDField(source="batch.id", read_only=True, allow_null=True)

    class Meta:
        model = GoodsReceiptItem
        fields = (
            "id",
            "po_item",
            "medicine_sku",
            "batch_id",
            "location",
            "quantity_received",
            "batch_number",
            "manufacturing_date",
            "expiry_date",
        )
        read_only_fields = ("id", "batch_id")

    def validate_batch_number(self, value: str) -> str:
        return validate_clean_code(value, "batch_number").upper()

    def validate_quantity_received(self, value: int) -> int:
        if value <= 0:
            raise serializers.ValidationError("Received quantity must be greater than zero.")
        return value

    def validate_manufacturing_date(self, value: date) -> date:
        if value > date.today():
            raise serializers.ValidationError("Manufacturing date cannot be in the future.")
        return value

    def validate(self, attrs: dict) -> dict:
        mfg = attrs.get("manufacturing_date")
        exp = attrs.get("expiry_date")
        if mfg and exp and exp <= mfg:
            raise serializers.ValidationError(
                {"expiry_date": "Expiry date must be after manufacturing date."}
            )
        if exp and exp <= date.today():
            raise serializers.ValidationError(
                {"expiry_date": "Cannot receive an already-expired batch."}
            )
        return attrs


class GoodsReceiptSerializer(serializers.ModelSerializer):
    """Serializer for Goods Receipts linked to Purchase Orders."""

    items = GoodsReceiptItemSerializer(many=True)
    po_number = serializers.CharField(source="purchase_order.po_number", read_only=True)
    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)

    class Meta:
        model = GoodsReceipt
        fields = (
            "id",
            "receipt_number",
            "purchase_order",
            "po_number",
            "warehouse",
            "warehouse_code",
            "received_by",
            "received_date",
            "status",
            "notes",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "warehouse",
            "received_by",
            "received_date",
            "status",
            "created_at",
            "updated_at",
        )

    def validate_receipt_number(self, value: str) -> str:
        return validate_clean_code(value, "receipt_number").upper()

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_items(self, items: list[dict]) -> list[dict]:
        if not items:
            raise serializers.ValidationError("At least one received item line is required.")
        return items


class SupplierPaymentSerializer(serializers.ModelSerializer):
    """Serializer for recording and reviewing supplier disbursements."""

    po_number = serializers.CharField(source="purchase_order.po_number", read_only=True)
    supplier_code = serializers.CharField(source="supplier.code", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)

    class Meta:
        model = SupplierPayment
        fields = (
            "id",
            "payment_reference",
            "purchase_order",
            "po_number",
            "supplier",
            "supplier_code",
            "supplier_name",
            "amount",
            "payment_method",
            "status",
            "paid_date",
            "recorded_by",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "supplier",
            "status",
            "paid_date",
            "recorded_by",
            "created_at",
            "updated_at",
        )

    def validate_payment_reference(self, value: str) -> str:
        return validate_clean_code(value, "payment_reference").upper()

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)
