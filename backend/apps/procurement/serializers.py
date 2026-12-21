"""Serializers for supplier registration, approval, and procurement workflows."""

from __future__ import annotations

from rest_framework import serializers

from apps.core.validators import validate_clean_code, validate_no_html_tags

from .models import Supplier, SupplierMedicine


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
