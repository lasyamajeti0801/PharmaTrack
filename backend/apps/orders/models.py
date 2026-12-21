"""Normalized relational models for pharmacy customers, sales orders, and distribution."""

from __future__ import annotations

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import UUIDTimeStampedModel


class CustomerType(models.TextChoices):
    """Institutional B2B pharmacy customer classifications (no patient records)."""

    RETAIL_PHARMACY = "retail_pharmacy", "Retail Pharmacy"
    HOSPITAL_PHARMACY = "hospital_pharmacy", "Hospital Pharmacy"
    CLINIC = "clinic", "Clinic Dispensary"
    WHOLESALER = "wholesaler", "Regional Wholesaler"


class PharmacyCustomer(UUIDTimeStampedModel):
    """Licensed institutional pharmacy or hospital customer account."""

    code = models.CharField(max_length=40, unique=True, db_index=True)
    name = models.CharField(max_length=180, db_index=True)
    customer_type = models.CharField(
        max_length=24,
        choices=CustomerType.choices,
        default=CustomerType.RETAIL_PHARMACY,
    )
    pharmacy_license = models.CharField(max_length=80, unique=True)
    contact_person = models.CharField(max_length=120, blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=64, blank=True)
    country = models.CharField(max_length=100, default="USA")
    credit_limit = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("25000.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    payment_terms_days = models.PositiveIntegerField(default=30)
    is_verified = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["is_active", "is_verified"]),
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"
