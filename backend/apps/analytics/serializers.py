"""Serializers for cold-chain telemetry and analytics endpoints."""

from __future__ import annotations

from rest_framework import serializers

from apps.core.validators import validate_clean_code, validate_no_html_tags

from .models import TemperatureLog


class TemperatureLogSerializer(serializers.ModelSerializer):
    """Serializer for cold-chain temperature readings and automatic excursion status."""

    warehouse_code = serializers.CharField(source="warehouse.code", read_only=True)
    location_code = serializers.CharField(source="location.code", read_only=True, default="")

    class Meta:
        model = TemperatureLog
        fields = (
            "id",
            "warehouse",
            "warehouse_code",
            "location",
            "location_code",
            "sensor_id",
            "temperature_celsius",
            "humidity_pct",
            "min_threshold_c",
            "max_threshold_c",
            "is_excursion",
            "recorded_at",
            "notes",
            "created_at",
        )
        read_only_fields = ("id", "is_excursion", "created_at")

    def validate_sensor_id(self, value: str) -> str:
        return validate_clean_code(value, "sensor_id").upper()

    def validate_notes(self, value: str) -> str:
        return validate_no_html_tags(value)

    def validate(self, attrs: dict) -> dict:
        min_t = attrs.get("min_threshold_c", getattr(self.instance, "min_threshold_c", 2))
        max_t = attrs.get("max_threshold_c", getattr(self.instance, "max_threshold_c", 8))
        if min_t >= max_t:
            raise serializers.ValidationError(
                {"max_threshold_c": "Max threshold must exceed minimum threshold."}
            )
        loc = attrs.get("location")
        wh = attrs.get("warehouse")
        if loc and wh and loc.warehouse_id != wh.id:
            raise serializers.ValidationError(
                {"location": "Location must belong to the selected warehouse."}
            )
        return attrs
