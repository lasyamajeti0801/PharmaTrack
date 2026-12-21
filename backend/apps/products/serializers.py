"""Serializers for pharmaceutical catalog management."""

from __future__ import annotations

from rest_framework import serializers

from apps.core.validators import validate_clean_code, validate_no_html_tags

from .models import MedicineCategory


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
