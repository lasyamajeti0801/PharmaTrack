"""Normalized relational models for warehouses, locations, inventory, and stock ledger."""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.core.models import UUIDTimeStampedModel
from apps.products.models import Medicine, StorageCondition


class Warehouse(UUIDTimeStampedModel):
    """Licensed pharmaceutical storage facility."""

    code = models.CharField(max_length=32, unique=True, db_index=True)
    name = models.CharField(max_length=150)
    address = models.TextField()
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80, blank=True)
    country = models.CharField(max_length=80)
    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_warehouses",
    )
    supports_cold_chain = models.BooleanField(default=True)
    capacity_units = models.PositiveIntegerField(default=100000)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class WarehouseLocation(UUIDTimeStampedModel):
    """Specific storage zone, aisle, rack, or cold room bin inside a warehouse."""

    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        related_name="locations",
    )
    code = models.CharField(max_length=48, db_index=True)
    zone_name = models.CharField(max_length=100)
    storage_condition = models.CharField(
        max_length=24,
        choices=StorageCondition.choices,
        default=StorageCondition.AMBIENT,
    )
    max_capacity = models.PositiveIntegerField(default=5000)
    is_quarantine_zone = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["warehouse", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["warehouse", "code"],
                name="uq_warehouse_location_code",
            )
        ]

    def __str__(self) -> str:
        return f"{self.warehouse.code}:{self.code}"


class InventoryItem(UUIDTimeStampedModel):
    """Current stock balance for a medicine at a warehouse and optional location."""

    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.PROTECT,
        related_name="inventory_items",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="inventory_items",
    )
    location = models.ForeignKey(
        WarehouseLocation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inventory_items",
    )
    quantity_on_hand = models.PositiveIntegerField(default=0)
    reserved_quantity = models.PositiveIntegerField(default=0)
    reorder_threshold = models.PositiveIntegerField(default=50)

    class Meta:
        ordering = ["warehouse", "medicine"]
        constraints = [
            models.UniqueConstraint(
                fields=["medicine", "warehouse", "location"],
                name="uq_inventory_med_wh_loc",
            ),
            models.CheckConstraint(
                condition=Q(reserved_quantity__lte=F("quantity_on_hand")),
                name="chk_reserved_lte_on_hand",
            ),
        ]
        indexes = [
            models.Index(fields=["warehouse", "medicine"]),
        ]

    @property
    def available_quantity(self) -> int:
        """Return unreserved stock available for allocation."""
        return max(0, self.quantity_on_hand - self.reserved_quantity)

    def __str__(self) -> str:
        return f"{self.medicine.sku} @ {self.warehouse.code}: {self.quantity_on_hand}"


class TransactionType(models.TextChoices):
    """Supported immutable inventory movement types."""

    STOCK_IN = "stock_in", "Stock Entry"
    STOCK_OUT = "stock_out", "Stock Removal"
    TRANSFER_IN = "transfer_in", "Transfer In"
    TRANSFER_OUT = "transfer_out", "Transfer Out"
    ADJUSTMENT = "adjustment", "Inventory Adjustment"
    RESERVATION = "reservation", "Stock Reservation"
    RELEASE = "release", "Reservation Release"


class StockTransaction(UUIDTimeStampedModel):
    """Immutable audit ledger entry for every inventory quantity change."""

    inventory_item = models.ForeignKey(
        InventoryItem,
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.PROTECT,
        related_name="stock_transactions",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="stock_transactions",
    )
    transaction_type = models.CharField(
        max_length=24,
        choices=TransactionType.choices,
        db_index=True,
    )
    quantity_delta = models.IntegerField()
    balance_after = models.PositiveIntegerField()
    reference_number = models.CharField(max_length=100, blank=True, db_index=True)
    idempotency_key = models.CharField(
        max_length=128,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
    )
    reason = models.CharField(max_length=255, blank=True)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_transactions",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["medicine", "created_at"]),
            models.Index(fields=["warehouse", "transaction_type", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.transaction_type} {self.quantity_delta:+d} ({self.medicine.sku})"
