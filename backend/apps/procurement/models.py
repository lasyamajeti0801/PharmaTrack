"""Normalized database models for suppliers and procurement workflows."""

from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import UUIDTimeStampedModel
from apps.products.models import Medicine


class Supplier(UUIDTimeStampedModel):
    """Approved pharmaceutical supplier and compliance profile."""

    code = models.CharField(max_length=40, unique=True, db_index=True)
    name = models.CharField(max_length=180, db_index=True)
    license_number = models.CharField(max_length=80, unique=True)
    tax_id = models.CharField(max_length=64, blank=True)
    contact_person = models.CharField(max_length=120, blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, default="USA")
    payment_terms_days = models.PositiveIntegerField(default=30)
    lead_time_days = models.PositiveIntegerField(default=7)
    reliability_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("100.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    is_approved = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["is_active", "is_approved"]),
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class SupplierMedicine(UUIDTimeStampedModel):
    """Catalog pricing and lead-time contract between a supplier and medicine."""

    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.CASCADE,
        related_name="catalog_items",
    )
    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.CASCADE,
        related_name="supplier_offerings",
    )
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    minimum_order_quantity = models.PositiveIntegerField(default=1)
    lead_time_days = models.PositiveIntegerField(default=7)
    is_preferred = models.BooleanField(default=False)

    class Meta:
        ordering = ["supplier__name", "medicine__brand_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["supplier", "medicine"],
                name="uq_supplier_medicine_offering",
            ),
        ]

    def clean(self) -> None:
        if self.minimum_order_quantity < 1:
            raise ValidationError(
                {"minimum_order_quantity": "Minimum order quantity must be at least 1."}
            )

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.supplier.code} -> {self.medicine.sku} (${self.unit_cost})"
