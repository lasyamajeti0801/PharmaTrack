"""Transactional procurement workflow services (approvals, goods receipt, payments)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import RoleChoices, User
from apps.batches.services import register_batch
from apps.inventory.services import StockOperationError
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification

from .models import (
    GoodsReceipt,
    GoodsReceiptItem,
    GoodsReceiptStatus,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseOrderStatus,
    SupplierPayment,
    SupplierPaymentStatus,
)

HIGH_VALUE_PO_THRESHOLD = Decimal("5000.00")


@transaction.atomic
def submit_purchase_order(po: PurchaseOrder) -> PurchaseOrder:
    """Move a draft Purchase Order into pending approval state."""
    locked = PurchaseOrder.objects.select_for_update().get(pk=po.pk)
    if locked.status != PurchaseOrderStatus.DRAFT:
        raise StockOperationError(
            "Only draft purchase orders can be submitted for approval.",
            code="invalid_po_state",
            status_code=409,
        )
    if not locked.items.exists():
        raise StockOperationError(
            "Cannot submit a purchase order with zero line items.",
            code="empty_purchase_order",
            status_code=400,
        )
    locked.status = PurchaseOrderStatus.PENDING_APPROVAL
    locked.save(update_fields=["status", "updated_at"])
    target = (
        RoleChoices.FINANCE_MANAGER
        if locked.total_amount >= HIGH_VALUE_PO_THRESHOLD
        else RoleChoices.PHARMACIST
    )
    emit_notification(
        title=f"PO awaiting approval: {locked.po_number}",
        message=(
            f"Purchase Order {locked.po_number} (${locked.total_amount}) requires sign-off."
        ),
        category=NotificationCategory.SYSTEM,
        severity=NotificationSeverity.INFO,
        target_role=target,
        reference_key=f"po-pending:{locked.id}",
    )
    return locked


@transaction.atomic
def approve_purchase_order(po: PurchaseOrder, *, approved_by: User) -> PurchaseOrder:
    """Approve a purchase order, enforcing Finance Manager approval above $5,000."""
    locked = PurchaseOrder.objects.select_for_update().get(pk=po.pk)
    if locked.status not in (PurchaseOrderStatus.DRAFT, PurchaseOrderStatus.PENDING_APPROVAL):
        raise StockOperationError(
            f"Purchase order {locked.po_number} cannot be approved from '{locked.status}'.",
            code="invalid_po_state",
            status_code=409,
        )
    if locked.total_amount >= HIGH_VALUE_PO_THRESHOLD and approved_by.role not in (
        RoleChoices.FINANCE_MANAGER,
        RoleChoices.SUPER_ADMIN,
    ):
        raise StockOperationError(
            f"Purchase orders >= ${HIGH_VALUE_PO_THRESHOLD} require Finance Manager approval.",
            code="finance_approval_required",
            status_code=403,
        )
    locked.status = PurchaseOrderStatus.APPROVED
    locked.approved_by = approved_by
    locked.approved_at = timezone.now()
    locked.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])
    return locked


@transaction.atomic
def dispatch_purchase_order(po: PurchaseOrder) -> PurchaseOrder:
    """Issue an approved Purchase Order to the supplier."""
    locked = PurchaseOrder.objects.select_for_update().select_related("supplier").get(pk=po.pk)
    if locked.status != PurchaseOrderStatus.APPROVED:
        raise StockOperationError(
            "Only approved purchase orders can be dispatched to suppliers.",
            code="invalid_po_state",
            status_code=409,
        )
    locked.status = PurchaseOrderStatus.ORDERED
    locked.save(update_fields=["status", "updated_at"])
    emit_notification(
        title=f"PO issued to {locked.supplier.name}: {locked.po_number}",
        message=f"Purchase order {locked.po_number} (${locked.total_amount}) sent to supplier.",
        category=NotificationCategory.SYSTEM,
        severity=NotificationSeverity.INFO,
        target_role=RoleChoices.SUPPLIER,
        reference_key=f"po-ordered:{locked.id}",
    )
    return locked


@transaction.atomic
def cancel_purchase_order(po: PurchaseOrder) -> PurchaseOrder:
    """Cancel an unreceived purchase order."""
    locked = PurchaseOrder.objects.select_for_update().get(pk=po.pk)
    if locked.status in (PurchaseOrderStatus.PARTIALLY_RECEIVED, PurchaseOrderStatus.RECEIVED):
        raise StockOperationError(
            "Cannot cancel a purchase order after goods receipt has started.",
            code="po_already_receiving",
            status_code=409,
        )
    locked.status = PurchaseOrderStatus.CANCELLED
    locked.save(update_fields=["status", "updated_at"])
    return locked


@transaction.atomic
def receive_goods(
    *,
    receipt_number: str,
    purchase_order: PurchaseOrder,
    items_data: list[dict[str, Any]],
    notes: str = "",
    performed_by: User | None = None,
) -> GoodsReceipt:
    """Receive ordered pharmaceutical stock, register traceable batches, and update PO status."""
    po = (
        PurchaseOrder.objects.select_for_update()
        .select_related("supplier", "warehouse")
        .get(pk=purchase_order.pk)
    )
    if po.status not in (
        PurchaseOrderStatus.APPROVED,
        PurchaseOrderStatus.ORDERED,
        PurchaseOrderStatus.PARTIALLY_RECEIVED,
    ):
        raise StockOperationError(
            f"Purchase order {po.po_number} must be approved or ordered before receiving goods.",
            code="invalid_po_state",
            status_code=409,
        )

    receipt = GoodsReceipt.objects.create(
        receipt_number=receipt_number.strip().upper(),
        purchase_order=po,
        warehouse=po.warehouse,
        received_by=performed_by,
        status=GoodsReceiptStatus.RECEIVED,
        notes=notes,
    )

    for entry in items_data:
        po_item: PurchaseOrderItem = PurchaseOrderItem.objects.select_for_update().select_related(
            "medicine"
        ).get(pk=entry["po_item"].pk)
        if po_item.purchase_order_id != po.id:
            raise StockOperationError(
                "Receipt line item does not belong to the specified Purchase Order.",
                code="po_item_mismatch",
                status_code=400,
            )
        qty = entry["quantity_received"]
        if qty > po_item.remaining_quantity:
            raise StockOperationError(
                f"Cannot receive {qty} units of {po_item.medicine.sku}; "
                f"only {po_item.remaining_quantity} remaining on PO.",
                code="over_receipt_rejected",
                status_code=409,
            )

        batch = register_batch(
            batch_number=entry["batch_number"],
            medicine=po_item.medicine,
            warehouse=po.warehouse,
            location=entry.get("location"),
            manufacturing_date=entry["manufacturing_date"],
            expiry_date=entry["expiry_date"],
            initial_quantity=qty,
            performed_by=performed_by,
        )
        GoodsReceiptItem.objects.create(
            goods_receipt=receipt,
            po_item=po_item,
            batch=batch,
            location=entry.get("location"),
            quantity_received=qty,
            batch_number=batch.batch_number,
            manufacturing_date=entry["manufacturing_date"],
            expiry_date=entry["expiry_date"],
        )
        po_item.quantity_received += qty
        po_item.save(update_fields=["quantity_received", "updated_at"])

    all_items = list(po.items.all())
    if all(item.remaining_quantity == 0 for item in all_items):
        po.status = PurchaseOrderStatus.RECEIVED
    else:
        po.status = PurchaseOrderStatus.PARTIALLY_RECEIVED
    po.save(update_fields=["status", "updated_at"])

    # Update supplier on-time reliability score gently when expected delivery date is recorded
    if po.expected_delivery_date:
        on_time = date.today() <= po.expected_delivery_date
        current = po.supplier.reliability_score
        target = Decimal("100.00") if on_time else Decimal("80.00")
        blended = (current * Decimal("0.80")) + (target * Decimal("0.20"))
        po.supplier.reliability_score = blended.quantize(Decimal("0.01"))
        po.supplier.save(update_fields=["reliability_score", "updated_at"])

    return receipt


@transaction.atomic
def record_supplier_payment(
    *,
    payment_reference: str,
    purchase_order: PurchaseOrder,
    amount: Decimal,
    payment_method: str,
    notes: str = "",
    performed_by: User | None = None,
) -> SupplierPayment:
    """Record a supplier disbursement while enforcing PO balance limits."""
    if amount <= Decimal("0.00"):
        raise StockOperationError(
            "Payment amount must be greater than zero.",
            code="invalid_payment_amount",
        )

    po = (
        PurchaseOrder.objects.select_for_update()
        .select_related("supplier")
        .get(pk=purchase_order.pk)
    )
    if po.status in (PurchaseOrderStatus.DRAFT, PurchaseOrderStatus.CANCELLED):
        raise StockOperationError(
            f"Cannot record supplier payment for a '{po.status}' Purchase Order.",
            code="invalid_po_state",
            status_code=409,
        )

    already_paid = sum(
        (
            p.amount
            for p in po.payments.filter(status=SupplierPaymentStatus.COMPLETED)
        ),
        Decimal("0.00"),
    )
    outstanding = po.total_amount - already_paid
    if amount > outstanding:
        raise StockOperationError(
            f"Payment (${amount}) exceeds outstanding PO balance (${outstanding}).",
            code="overpayment_rejected",
            status_code=409,
        )

    return SupplierPayment.objects.create(
        payment_reference=payment_reference.strip().upper(),
        purchase_order=po,
        supplier=po.supplier,
        amount=amount,
        payment_method=payment_method,
        status=SupplierPaymentStatus.COMPLETED,
        recorded_by=performed_by,
        notes=notes,
    )
