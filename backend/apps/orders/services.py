"""Transactional order validation, stock reservation, and distribution services."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db import transaction

from apps.accounts.models import RoleChoices, User
from apps.batches.models import BatchStatus, MedicineBatch
from apps.inventory.services import StockOperationError
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification

from .models import SalesOrder, SalesOrderStatus


@transaction.atomic
def submit_sales_order(order: SalesOrder) -> SalesOrder:
    """Validate draft order items and move to SUBMITTED for pharmacist/finance review."""
    locked = (
        SalesOrder.objects.select_for_update()
        .select_related("customer", "warehouse")
        .prefetch_related("items", "items__medicine")
        .get(pk=order.pk)
    )
    if locked.status != SalesOrderStatus.DRAFT:
        raise StockOperationError(
            "Only draft sales orders can be submitted.",
            code="invalid_order_state",
            status_code=409,
        )
    if not locked.items.exists():
        raise StockOperationError(
            "Sales order must contain at least one line item.",
            code="empty_order",
            status_code=400,
        )
    locked.status = SalesOrderStatus.SUBMITTED
    locked.save(update_fields=["status", "updated_at"])
    return locked


@transaction.atomic
def approve_sales_order(order: SalesOrder, *, approved_by: User) -> SalesOrder:
    """Validate credit limit, license status, cold-chain capability, and non-expired stock."""
    locked = (
        SalesOrder.objects.select_for_update()
        .select_related("customer", "warehouse")
        .prefetch_related("items", "items__medicine")
        .get(pk=order.pk)
    )
    if locked.status not in (SalesOrderStatus.DRAFT, SalesOrderStatus.SUBMITTED):
        raise StockOperationError(
            f"Sales order {locked.order_number} cannot be approved from '{locked.status}'.",
            code="invalid_order_state",
            status_code=409,
        )
    if not locked.customer.is_active or not locked.customer.is_verified:
        raise StockOperationError(
            "Customer pharmacy license is unverified or inactive.",
            code="unverified_customer",
            status_code=409,
        )

    open_exposure = sum(
        (
            so.total_amount
            for so in SalesOrder.objects.filter(
                customer=locked.customer,
                status__in=[
                    SalesOrderStatus.APPROVED,
                    SalesOrderStatus.RESERVED,
                    SalesOrderStatus.SHIPPED,
                ],
            )
            if so.id != locked.id
        ),
        Decimal("0.00"),
    )
    if (open_exposure + locked.total_amount) > locked.customer.credit_limit:
        raise StockOperationError(
            f"Order total (${locked.total_amount}) exceeds customer remaining credit limit "
            f"(${max(Decimal('0.00'), locked.customer.credit_limit - open_exposure)}).",
            code="credit_limit_exceeded",
            status_code=409,
        )

    today = date.today()
    for line in locked.items.all():
        if line.medicine.cold_chain_required and not locked.warehouse.supports_cold_chain:
            raise StockOperationError(
                f"Warehouse {locked.warehouse.code} lacks cold-chain support for "
                f"{line.medicine.sku}.",
                code="cold_chain_mismatch",
                status_code=409,
            )
        valid_units = sum(
            MedicineBatch.objects.filter(
                medicine=line.medicine,
                warehouse=locked.warehouse,
                status=BatchStatus.ACTIVE,
                expiry_date__gt=today,
                quantity_remaining__gt=0,
            ).values_list("quantity_remaining", flat=True)
        )
        if valid_units < line.quantity_ordered:
            raise StockOperationError(
                f"Insufficient non-expired stock for {line.medicine.sku} "
                f"({valid_units} valid units vs {line.quantity_ordered} requested).",
                code="insufficient_valid_stock",
                status_code=409,
            )

    locked.status = SalesOrderStatus.APPROVED
    locked.approved_by = approved_by
    locked.save(update_fields=["status", "approved_by", "updated_at"])

    emit_notification(
        title=f"Sales order approved: {locked.order_number}",
        message=f"Order {locked.order_number} for {locked.customer.name} cleared for reservation.",
        category=NotificationCategory.ORDER,
        severity=NotificationSeverity.INFO,
        target_role=RoleChoices.WAREHOUSE_MANAGER,
        reference_key=f"so-approved:{locked.id}",
    )
    return locked


@transaction.atomic
def reject_sales_order(order: SalesOrder, *, reason: str = "") -> SalesOrder:
    """Reject and cancel an unshipped draft or submitted sales order."""
    locked = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if locked.status not in (SalesOrderStatus.DRAFT, SalesOrderStatus.SUBMITTED):
        raise StockOperationError(
            "Only draft or submitted orders can be rejected.",
            code="invalid_order_state",
            status_code=409,
        )
    locked.status = SalesOrderStatus.CANCELLED
    if reason:
        locked.notes = f"{locked.notes}\nRejected: {reason}".strip()
    locked.save(update_fields=["status", "notes", "updated_at"])
    return locked
