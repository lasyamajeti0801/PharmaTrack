"""Serializers for warehouse and inventory management."""

from __future__ import annotations

from rest_framework import serializers

from apps.core.validators import validate_clean_code, validate_no_html_tags

from .models import Warehouse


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
