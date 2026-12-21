"""Transactional procurement workflow services (approvals, goods receipt, payments)."""

from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import RoleChoices, User
from apps.inventory.services import StockOperationError
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification

from .models import PurchaseOrder, PurchaseOrderStatus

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
