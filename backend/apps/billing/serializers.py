"""Serializers for billing, invoices, taxes, discounts, and payments."""

from __future__ import annotations

from django.db import transaction
from rest_framework import serializers

from apps.core.validators import validate_clean_code, validate_no_html_tags
from apps.orders.models import SalesOrder

from .models import DiscountRule, Invoice, InvoiceItem, PaymentTransaction, TaxRule


class TaxRuleSerializer(serializers.ModelSerializer):
    """Serializer for configurable pharmaceutical billing tax rules."""

    class Meta:
        model = TaxRule
        fields = (
            "id",
            "code",
            "name",
            "rate_percentage",
            "region",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_code(self, value: str) -> str:
        return validate_clean_code(value, "code").upper()

    def validate_name(self, value: str) -> str:
        return validate_no_html_tags(value)


class DiscountRuleSerializer(serializers.ModelSerializer):
    """Serializer for promotional and contract invoice discount rules."""

    class Meta:
        model = DiscountRule
        fields = (
            "id",
            "code",
            "name",
            "discount_type",
            "value",
            "minimum_order_amount",
            "max_discount_amount",
            "valid_from",
            "valid_until",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_code(self, value: str) -> str:
        return validate_clean_code(value, "code").upper()

    def validate_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate(self, attrs: dict) -> dict:
        if (
            attrs.get("discount_type") == "percentage"
            and attrs.get("value") is not None
            and attrs["value"] > 100
        ):
            raise serializers.ValidationError({"value": "Percentage discount cannot exceed 100%."})
        return attrs


class InvoiceItemSerializer(serializers.ModelSerializer):
    """Line item serializer for invoices."""

    medicine_sku = serializers.CharField(source="medicine.sku", read_only=True)
    line_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = InvoiceItem
        fields = (
            "id",
            "medicine",
            "medicine_sku",
            "description",
            "quantity",
            "unit_price",
            "line_total",
        )
        read_only_fields = ("id", "line_total")


class InvoiceSerializer(serializers.ModelSerializer):
    """Read/write serializer for itemized pharmaceutical invoices."""

    items = InvoiceItemSerializer(many=True)
    customer_code = serializers.CharField(source="customer.code", read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    order_number = serializers.CharField(
        source="sales_order.order_number", read_only=True, default=""
    )
    tax_rule_code = serializers.CharField(source="tax_rule.code", read_only=True, default="")
    discount_rule_code = serializers.CharField(
        source="discount_rule.code", read_only=True, default=""
    )
    balance_due = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Invoice
        fields = (
            "id",
            "invoice_number",
            "sales_order",
            "order_number",
            "customer",
            "customer_code",
            "customer_name",
            "tax_rule",
            "tax_rule_code",
            "discount_rule",
            "discount_rule_code",
            "issue_date",
            "due_date",
            "status",
            "subtotal_amount",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "amount_paid",
            "balance_due",
            "currency",
            "notes",
            "items",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "status",
            "subtotal_amount",
            "total_amount",
            "amount_paid",
            "balance_due",
            "created_at",
            "updated_at",
        )

    def validate_invoice_number(self, value: str) -> str:
        return validate_clean_code(value, "invoice_number").upper()

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_items(self, items: list[dict]) -> list[dict]:
        if not items:
            raise serializers.ValidationError("At least one invoice line item is required.")
        return items

    @transaction.atomic
    def create(self, validated_data: dict) -> Invoice:
        items_data = validated_data.pop("items")
        invoice = Invoice.objects.create(**validated_data)
        for item_data in items_data:
            InvoiceItem.objects.create(invoice=invoice, **item_data)
        invoice.recalculate_totals()
        return invoice


class GenerateInvoiceFromOrderSerializer(serializers.Serializer):
    """Input payload for generating an invoice directly from a SalesOrder."""

    sales_order = serializers.PrimaryKeyRelatedField(queryset=SalesOrder.objects.all())
    invoice_number = serializers.CharField(max_length=64, required=False, allow_blank=True)
    due_date = serializers.DateField(required=False, allow_null=True)
    tax_rule = serializers.PrimaryKeyRelatedField(
        queryset=TaxRule.objects.filter(is_active=True),
        required=False,
        allow_null=True,
    )
    notes = serializers.CharField(required=False, default="", allow_blank=True)

    def validate_invoice_number(self, value: str) -> str:
        return validate_clean_code(value, "invoice_number").upper() if value else ""

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)


class PaymentTransactionSerializer(serializers.ModelSerializer):
    """Serializer for customer payment transactions linked to Invoices."""

    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    customer_code = serializers.CharField(source="customer.code", read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)

    class Meta:
        model = PaymentTransaction
        fields = (
            "id",
            "transaction_reference",
            "invoice",
            "invoice_number",
            "customer",
            "customer_code",
            "customer_name",
            "amount",
            "payment_method",
            "status",
            "paid_at",
            "recorded_by",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "customer",
            "status",
            "paid_at",
            "recorded_by",
            "created_at",
            "updated_at",
        )

    def validate_transaction_reference(self, value: str) -> str:
        return validate_clean_code(value, "transaction_reference").upper()

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)
