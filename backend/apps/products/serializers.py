"""Serializers for pharmaceutical catalog management."""

from __future__ import annotations

from rest_framework import serializers

from apps.core.validators import validate_clean_code, validate_no_html_tags

from .models import DosageForm, Manufacturer, Medicine, MedicineCategory


class MedicineCategorySerializer(serializers.ModelSerializer):
    """Serializer for medicine therapeutic categories."""

    medicine_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = MedicineCategory
        fields = (
            "id",
            "name",
            "code",
            "description",
            "is_active",
            "medicine_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at", "medicine_count")

    def validate_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_code(self, value: str) -> str:
        return validate_clean_code(value, "code").upper()

    def validate_description(self, value: str) -> str:
        return validate_no_html_tags(value)


class ManufacturerSerializer(serializers.ModelSerializer):
    """Serializer for licensed pharmaceutical manufacturers and GMP metadata."""

    medicine_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Manufacturer
        fields = (
            "id",
            "name",
            "code",
            "country",
            "gmp_certificate_number",
            "contact_email",
            "phone",
            "is_active",
            "medicine_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at", "medicine_count")

    def validate_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_code(self, value: str) -> str:
        return validate_clean_code(value, "code").upper()

    def validate_country(self, value: str) -> str:
        return validate_no_html_tags(value)


class DosageFormSerializer(serializers.ModelSerializer):
    """Serializer for pharmaceutical dosage forms and administration routes."""

    medicine_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = DosageForm
        fields = (
            "id",
            "name",
            "code",
            "route_of_administration",
            "unit_of_measure",
            "description",
            "medicine_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at", "medicine_count")

    def validate_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_code(self, value: str) -> str:
        return validate_clean_code(value, "code").upper()

    def validate_route_of_administration(self, value: str) -> str:
        return validate_no_html_tags(value)


class MedicineSerializer(serializers.ModelSerializer):
    """Serializer for creating, updating, and reading pharmaceutical SKUs."""

    category_name = serializers.CharField(source="category.name", read_only=True)
    manufacturer_name = serializers.CharField(source="manufacturer.name", read_only=True)
    dosage_form_name = serializers.CharField(source="dosage_form.name", read_only=True)

    class Meta:
        model = Medicine
        fields = (
            "id",
            "sku",
            "ndc_code",
            "barcode",
            "generic_name",
            "brand_name",
            "category",
            "category_name",
            "manufacturer",
            "manufacturer_name",
            "dosage_form",
            "dosage_form_name",
            "strength",
            "pack_size",
            "unit_price",
            "reorder_level",
            "storage_condition",
            "cold_chain_required",
            "min_storage_temp_c",
            "max_storage_temp_c",
            "requires_controlled_handling",
            "is_active",
            "description",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_sku(self, value: str) -> str:
        return validate_clean_code(value, "sku").upper()

    def validate_generic_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_brand_name(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate_description(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate(self, attrs: dict) -> dict:
        min_t = attrs.get(
            "min_storage_temp_c",
            getattr(self.instance, "min_storage_temp_c", None),
        )
        max_t = attrs.get(
            "max_storage_temp_c",
            getattr(self.instance, "max_storage_temp_c", None),
        )
        if min_t is not None and max_t is not None and min_t > max_t:
            raise serializers.ValidationError(
                {"min_storage_temp_c": "Minimum storage temperature cannot exceed maximum."}
            )
        return attrs
