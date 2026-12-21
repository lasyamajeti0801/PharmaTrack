"""Normalized relational models for pharmaceutical products and catalog metadata."""

from __future__ import annotations

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from apps.core.models import UUIDTimeStampedModel


class StorageCondition(models.TextChoices):
    """Standard pharmaceutical storage temperature classifications."""

    AMBIENT = "ambient", "Ambient (15°C - 25°C)"
    COOL = "cool", "Cool (8°C - 15°C)"
    REFRIGERATED = "refrigerated", "Refrigerated (2°C - 8°C)"
    FROZEN = "frozen", "Frozen (-20°C or below)"


class MedicineCategory(UUIDTimeStampedModel):
    """Therapeutic or operational classification of medicines."""

    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=32, unique=True, db_index=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Medicine categories"

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class Manufacturer(UUIDTimeStampedModel):
    """Licensed pharmaceutical manufacturer record."""

    name = models.CharField(max_length=180, unique=True)
    code = models.CharField(max_length=40, unique=True, db_index=True)
    country = models.CharField(max_length=80)
    gmp_certificate_number = models.CharField(max_length=80, blank=True)
    contact_email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class DosageForm(UUIDTimeStampedModel):
    """Pharmaceutical dosage form and route of administration."""

    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=32, unique=True, db_index=True)
    route_of_administration = models.CharField(max_length=80)
    unit_of_measure = models.CharField(max_length=32, default="unit")
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.route_of_administration})"


class Medicine(UUIDTimeStampedModel):
    """Core pharmaceutical SKU entity."""

    sku = models.CharField(max_length=64, unique=True, db_index=True)
    ndc_code = models.CharField(max_length=64, blank=True, db_index=True)
    barcode = models.CharField(max_length=128, unique=True, null=True, blank=True, db_index=True)
    generic_name = models.CharField(max_length=180, db_index=True)
    brand_name = models.CharField(max_length=180, db_index=True)
    category = models.ForeignKey(
        MedicineCategory,
        on_delete=models.PROTECT,
        related_name="medicines",
    )
    manufacturer = models.ForeignKey(
        Manufacturer,
        on_delete=models.PROTECT,
        related_name="medicines",
    )
    dosage_form = models.ForeignKey(
        DosageForm,
        on_delete=models.PROTECT,
        related_name="medicines",
    )
    strength = models.CharField(max_length=80)
    pack_size = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    reorder_level = models.PositiveIntegerField(default=50)
    storage_condition = models.CharField(
        max_length=24,
        choices=StorageCondition.choices,
        default=StorageCondition.AMBIENT,
        db_index=True,
    )
    cold_chain_required = models.BooleanField(default=False, db_index=True)
    min_storage_temp_c = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("15.00"),
    )
    max_storage_temp_c = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("25.00"),
    )
    requires_controlled_handling = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["brand_name", "generic_name"]
        indexes = [
            models.Index(fields=["category", "is_active"]),
            models.Index(fields=["manufacturer", "is_active"]),
        ]

    def clean(self) -> None:
        if self.min_storage_temp_c > self.max_storage_temp_c:
            raise ValidationError(
                {"min_storage_temp_c": "Minimum storage temperature cannot exceed maximum."}
            )
        if self.storage_condition in {StorageCondition.REFRIGERATED, StorageCondition.FROZEN}:
            self.cold_chain_required = True

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.brand_name} ({self.generic_name} {self.strength}) [{self.sku}]"
