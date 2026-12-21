"""Transactional domain services for safe inventory stock mutations."""

from __future__ import annotations

from django.db import transaction

from apps.accounts.models import User
from apps.products.models import Medicine

from .models import (
    InventoryItem,
    StockTransaction,
    TransactionType,
    Warehouse,
    WarehouseLocation,
)


class StockOperationError(Exception):
    """Domain error raised for invalid or unsafe stock operations."""

    def __init__(self, message: str, code: str = "stock_error", status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


def _validate_location_for_warehouse(
    warehouse: Warehouse, location: WarehouseLocation | None
) -> None:
    if location is not None and location.warehouse_id != warehouse.id:
        raise StockOperationError(
            "Selected warehouse location does not belong to the target warehouse.",
            code="location_warehouse_mismatch",
            status_code=400,
        )


def _check_idempotency(idempotency_key: str | None) -> None:
    if (
        idempotency_key
        and StockTransaction.objects.filter(idempotency_key=idempotency_key).exists()
    ):
        raise StockOperationError(
            "Duplicate inventory transaction rejected.",
            code="duplicate_transaction",
            status_code=409,
        )


@transaction.atomic
def record_stock_entry(
    *,
    medicine: Medicine,
    warehouse: Warehouse,
    quantity: int,
    performed_by: User | None = None,
    location: WarehouseLocation | None = None,
    reference_number: str = "",
    idempotency_key: str | None = None,
    reason: str = "Stock receipt",
) -> StockTransaction:
    """Atomically add stock into a warehouse inventory balance and record ledger entry."""
    if quantity <= 0:
        raise StockOperationError("Stock entry quantity must be positive.", code="invalid_quantity")
    if not medicine.is_active:
        raise StockOperationError(
            "Cannot receive stock for an inactive medicine.", code="inactive_medicine"
        )
    if not warehouse.is_active:
        raise StockOperationError(
            "Cannot receive stock into an inactive warehouse.", code="inactive_warehouse"
        )

    _validate_location_for_warehouse(warehouse, location)
    _check_idempotency(idempotency_key)

    item, created = InventoryItem.objects.select_for_update().get_or_create(
        medicine=medicine,
        warehouse=warehouse,
        location=location,
        defaults={
            "quantity_on_hand": 0,
            "reserved_quantity": 0,
            "reorder_threshold": medicine.reorder_level,
        },
    )
    if not created:
        item = InventoryItem.objects.select_for_update().get(pk=item.pk)

    item.quantity_on_hand += quantity
    item.save(update_fields=["quantity_on_hand", "updated_at"])

    return StockTransaction.objects.create(
        inventory_item=item,
        medicine=medicine,
        warehouse=warehouse,
        transaction_type=TransactionType.STOCK_IN,
        quantity_delta=quantity,
        balance_after=item.quantity_on_hand,
        reference_number=reference_number,
        idempotency_key=idempotency_key or None,
        reason=reason,
        performed_by=performed_by,
    )


@transaction.atomic
def record_stock_removal(
    *,
    medicine: Medicine,
    warehouse: Warehouse,
    quantity: int,
    performed_by: User | None = None,
    location: WarehouseLocation | None = None,
    reference_number: str = "",
    idempotency_key: str | None = None,
    reason: str = "Stock dispatch",
) -> StockTransaction:
    """Atomically deduct unreserved stock while preventing negative balances."""
    if quantity <= 0:
        raise StockOperationError(
            "Stock removal quantity must be positive.", code="invalid_quantity"
        )
    _validate_location_for_warehouse(warehouse, location)
    _check_idempotency(idempotency_key)

    item = (
        InventoryItem.objects.select_for_update()
        .filter(medicine=medicine, warehouse=warehouse, location=location)
        .first()
    )
    if item is None:
        raise StockOperationError(
            "No inventory record exists for the specified medicine and warehouse location.",
            code="inventory_not_found",
            status_code=404,
        )

    if item.available_quantity < quantity:
        raise StockOperationError(
            f"Insufficient available stock ({item.available_quantity} available, "
            f"{quantity} requested).",
            code="insufficient_stock",
            status_code=409,
        )

    item.quantity_on_hand -= quantity
    item.save(update_fields=["quantity_on_hand", "updated_at"])

    return StockTransaction.objects.create(
        inventory_item=item,
        medicine=medicine,
        warehouse=warehouse,
        transaction_type=TransactionType.STOCK_OUT,
        quantity_delta=-quantity,
        balance_after=item.quantity_on_hand,
        reference_number=reference_number,
        idempotency_key=idempotency_key or None,
        reason=reason,
        performed_by=performed_by,
    )
