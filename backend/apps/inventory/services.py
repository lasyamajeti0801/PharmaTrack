"""Transactional domain services for safe inventory stock mutations."""

from __future__ import annotations

from django.db import transaction

from apps.accounts.models import RoleChoices, User
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification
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


def evaluate_low_stock_alert(item: InventoryItem) -> None:
    """Emit a low-stock notification when balance falls at or below reorder threshold."""
    if item.quantity_on_hand <= item.reorder_threshold:
        severity = (
            NotificationSeverity.CRITICAL
            if item.quantity_on_hand == 0
            else NotificationSeverity.WARNING
        )
        emit_notification(
            title=f"Low stock alert: {item.medicine.brand_name} ({item.medicine.sku})",
            message=(
                f"Warehouse {item.warehouse.code} has {item.quantity_on_hand} units remaining "
                f"(threshold: {item.reorder_threshold})."
            ),
            category=NotificationCategory.LOW_STOCK,
            severity=severity,
            target_role=RoleChoices.WAREHOUSE_MANAGER,
            reference_key=f"low_stock:{item.id}",
            metadata={
                "inventory_item_id": str(item.id),
                "medicine_sku": item.medicine.sku,
                "warehouse_code": item.warehouse.code,
                "quantity_on_hand": item.quantity_on_hand,
                "reorder_threshold": item.reorder_threshold,
            },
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
    evaluate_low_stock_alert(item)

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


@transaction.atomic
def transfer_stock(
    *,
    medicine: Medicine,
    source_warehouse: Warehouse,
    destination_warehouse: Warehouse,
    quantity: int,
    performed_by: User | None = None,
    source_location: WarehouseLocation | None = None,
    destination_location: WarehouseLocation | None = None,
    reference_number: str = "",
    idempotency_key: str | None = None,
    reason: str = "Inter-warehouse stock transfer",
) -> tuple[StockTransaction, StockTransaction]:
    """Atomically move stock between two warehouse locations with cold-chain checks."""
    if quantity <= 0:
        raise StockOperationError("Transfer quantity must be positive.", code="invalid_quantity")
    if (
        source_warehouse.id == destination_warehouse.id
        and (source_location.id if source_location else None)
        == (destination_location.id if destination_location else None)
    ):
        raise StockOperationError(
            "Source and destination must be different.",
            code="same_source_destination",
        )
    if not destination_warehouse.is_active:
        raise StockOperationError(
            "Destination warehouse is inactive.", code="inactive_warehouse"
        )
    if medicine.cold_chain_required and not destination_warehouse.supports_cold_chain:
        raise StockOperationError(
            "Cold-chain medicine cannot be transferred to a non-cold-chain warehouse.",
            code="cold_chain_incompatible",
        )

    _validate_location_for_warehouse(source_warehouse, source_location)
    _validate_location_for_warehouse(destination_warehouse, destination_location)

    out_key = f"{idempotency_key}:out" if idempotency_key else None
    in_key = f"{idempotency_key}:in" if idempotency_key else None
    _check_idempotency(out_key)
    _check_idempotency(in_key)

    source_item = (
        InventoryItem.objects.select_for_update()
        .filter(medicine=medicine, warehouse=source_warehouse, location=source_location)
        .first()
    )
    if source_item is None or source_item.available_quantity < quantity:
        avail = source_item.available_quantity if source_item else 0
        raise StockOperationError(
            f"Insufficient available stock at source ({avail} available, {quantity} requested).",
            code="insufficient_stock",
            status_code=409,
        )

    dest_item, created = InventoryItem.objects.select_for_update().get_or_create(
        medicine=medicine,
        warehouse=destination_warehouse,
        location=destination_location,
        defaults={
            "quantity_on_hand": 0,
            "reserved_quantity": 0,
            "reorder_threshold": medicine.reorder_level,
        },
    )
    if not created:
        dest_item = InventoryItem.objects.select_for_update().get(pk=dest_item.pk)

    source_item.quantity_on_hand -= quantity
    source_item.save(update_fields=["quantity_on_hand", "updated_at"])
    evaluate_low_stock_alert(source_item)

    dest_item.quantity_on_hand += quantity
    dest_item.save(update_fields=["quantity_on_hand", "updated_at"])

    tx_out = StockTransaction.objects.create(
        inventory_item=source_item,
        medicine=medicine,
        warehouse=source_warehouse,
        transaction_type=TransactionType.TRANSFER_OUT,
        quantity_delta=-quantity,
        balance_after=source_item.quantity_on_hand,
        reference_number=reference_number,
        idempotency_key=out_key,
        reason=reason,
        performed_by=performed_by,
    )
    tx_in = StockTransaction.objects.create(
        inventory_item=dest_item,
        medicine=medicine,
        warehouse=destination_warehouse,
        transaction_type=TransactionType.TRANSFER_IN,
        quantity_delta=quantity,
        balance_after=dest_item.quantity_on_hand,
        reference_number=reference_number,
        idempotency_key=in_key,
        reason=reason,
        performed_by=performed_by,
    )
    return tx_out, tx_in


@transaction.atomic
def adjust_stock(
    *,
    medicine: Medicine,
    warehouse: Warehouse,
    quantity_delta: int,
    reason: str,
    performed_by: User | None = None,
    location: WarehouseLocation | None = None,
    reference_number: str = "",
    idempotency_key: str | None = None,
) -> StockTransaction:
    """Atomically reconcile inventory balance up or down with mandatory audit reason."""
    if quantity_delta == 0:
        raise StockOperationError(
            "Adjustment quantity_delta must be non-zero.", code="invalid_delta"
        )
    cleaned_reason = reason.strip()
    if not cleaned_reason:
        raise StockOperationError(
            "An audit reason is required for inventory adjustments.", code="missing_reason"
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

    new_balance = item.quantity_on_hand + quantity_delta
    if new_balance < 0:
        raise StockOperationError(
            "Adjustment would result in negative stock quantity.",
            code="negative_stock_blocked",
            status_code=409,
        )
    if new_balance < item.reserved_quantity:
        raise StockOperationError(
            f"Adjustment cannot reduce on-hand stock below reserved quantity "
            f"({item.reserved_quantity}).",
            code="below_reserved_stock",
            status_code=409,
        )

    item.quantity_on_hand = new_balance
    item.save(update_fields=["quantity_on_hand", "updated_at"])
    if quantity_delta < 0:
        evaluate_low_stock_alert(item)

    return StockTransaction.objects.create(
        inventory_item=item,
        medicine=medicine,
        warehouse=warehouse,
        transaction_type=TransactionType.ADJUSTMENT,
        quantity_delta=quantity_delta,
        balance_after=item.quantity_on_hand,
        reference_number=reference_number,
        idempotency_key=idempotency_key or None,
        reason=cleaned_reason,
        performed_by=performed_by,
    )
