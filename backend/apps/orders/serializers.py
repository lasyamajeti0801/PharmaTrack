"""Serializers for pharmacy customers, sales orders, and distribution."""

from __future__ import annotations

from rest_framework import serializers

from apps.core.validators import validate_clean_code, validate_no_html_tags

from .models import PharmacyCustomer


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
