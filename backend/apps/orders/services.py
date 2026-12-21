"""Transactional order validation, stock reservation, and distribution services."""

from __future__ import annotations

import hashlib
from datetime import date
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import RoleChoices, User
from apps.batches.models import BatchStatus, MedicineBatch
from apps.inventory.models import InventoryItem, StockTransaction, TransactionType
from apps.inventory.services import StockOperationError, record_stock_entry
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification

from .models import (
    DeliveryCheckpoint,
    Distributor,
    OrderBatchReservation,
    OrderReturn,
    ProofOfDelivery,
    ReturnCondition,
    ReturnStatus,
    SalesOrder,
    SalesOrderStatus,
    Shipment,
    ShipmentStatus,
)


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


@transaction.atomic
def reserve_order_stock(order: SalesOrder, *, performed_by: User | None = None) -> SalesOrder:
    """Reserve non-expired warehouse stock in FEFO order against an approved SalesOrder."""
    locked = (
        SalesOrder.objects.select_for_update()
        .select_related("warehouse", "customer")
        .prefetch_related("items", "items__medicine")
        .get(pk=order.pk)
    )
    if locked.status != SalesOrderStatus.APPROVED:
        raise StockOperationError(
            "Only approved sales orders can reserve inventory.",
            code="invalid_order_state",
            status_code=409,
        )

    today = date.today()
    for line in locked.items.all():
        batches = list(
            MedicineBatch.objects.select_for_update()
            .select_related("location")
            .filter(
                medicine=line.medicine,
                warehouse=locked.warehouse,
                status=BatchStatus.ACTIVE,
                expiry_date__gt=today,
                quantity_remaining__gt=0,
            )
            .order_by("expiry_date", "created_at")
        )
        needed = line.quantity_ordered
        for batch in batches:
            if needed == 0:
                break
            open_batch_reserved = sum(
                OrderBatchReservation.objects.filter(batch=batch).values_list(
                    "quantity_reserved", flat=True
                )
            )
            batch_free = max(0, batch.quantity_remaining - open_batch_reserved)
            if batch_free == 0:
                continue

            item = (
                InventoryItem.objects.select_for_update()
                .filter(
                    medicine=line.medicine,
                    warehouse=locked.warehouse,
                    location=batch.location,
                )
                .first()
            )
            if item is None or item.available_quantity == 0:
                continue

            take = min(needed, batch_free, item.available_quantity)
            if take <= 0:
                continue

            item.reserved_quantity += take
            item.save(update_fields=["reserved_quantity", "updated_at"])

            StockTransaction.objects.create(
                inventory_item=item,
                medicine=line.medicine,
                warehouse=locked.warehouse,
                transaction_type=TransactionType.RESERVATION,
                quantity_delta=0,
                balance_after=item.quantity_on_hand,
                reference_number=locked.order_number,
                reason=(
                    f"Reserved {take} units (Batch {batch.batch_number}) "
                    f"for {locked.order_number}"
                )[:255],
                performed_by=performed_by,
            )
            OrderBatchReservation.objects.create(
                sales_order_item=line,
                batch=batch,
                inventory_item=item,
                quantity_reserved=take,
            )
            needed -= take

        if needed > 0:
            raise StockOperationError(
                f"Insufficient available FEFO stock to reserve {line.medicine.sku}.",
                code="insufficient_available_stock",
                status_code=409,
            )
        line.quantity_reserved = line.quantity_ordered
        line.save(update_fields=["quantity_reserved", "updated_at"])

    locked.status = SalesOrderStatus.RESERVED
    locked.save(update_fields=["status", "updated_at"])
    return locked


@transaction.atomic
def release_order_reservation(
    order: SalesOrder, *, performed_by: User | None = None
) -> SalesOrder:
    """Release reserved stock back to available inventory for an unshipped order."""
    locked = (
        SalesOrder.objects.select_for_update()
        .select_related("warehouse")
        .prefetch_related("items", "items__reservations")
        .get(pk=order.pk)
    )
    if locked.status != SalesOrderStatus.RESERVED:
        raise StockOperationError(
            "Only reserved orders can release stock reservations.",
            code="invalid_order_state",
            status_code=409,
        )

    for line in locked.items.all():
        for res in list(line.reservations.select_related("inventory_item", "batch").all()):
            item = InventoryItem.objects.select_for_update().get(pk=res.inventory_item_id)
            item.reserved_quantity = max(0, item.reserved_quantity - res.quantity_reserved)
            item.save(update_fields=["reserved_quantity", "updated_at"])
            StockTransaction.objects.create(
                inventory_item=item,
                medicine=line.medicine,
                warehouse=locked.warehouse,
                transaction_type=TransactionType.RELEASE,
                quantity_delta=0,
                balance_after=item.quantity_on_hand,
                reference_number=locked.order_number,
                reason=f"Released reservation from {locked.order_number}",
                performed_by=performed_by,
            )
            res.delete()
        line.quantity_reserved = 0
        line.save(update_fields=["quantity_reserved", "updated_at"])

    locked.status = SalesOrderStatus.APPROVED
    locked.save(update_fields=["status", "updated_at"])
    return locked


@transaction.atomic
def create_shipment(
    *,
    shipment_number: str,
    sales_order: SalesOrder,
    carrier_name: str,
    distributor: Distributor | None = None,
    tracking_number: str = "",
    estimated_arrival: date | None = None,
    cold_chain_container: bool | None = None,
    notes: str = "",
    performed_by: User | None = None,
) -> Shipment:
    """Dispatch reserved FEFO inventory and create a tracked outbound Shipment."""
    locked = (
        SalesOrder.objects.select_for_update()
        .select_related("warehouse", "customer")
        .prefetch_related("items", "items__medicine")
        .get(pk=sales_order.pk)
    )
    if locked.status == SalesOrderStatus.APPROVED:
        locked = reserve_order_stock(locked, performed_by=performed_by)
    elif locked.status != SalesOrderStatus.RESERVED:
        raise StockOperationError(
            f"Sales order {locked.order_number} must be approved or reserved before shipping.",
            code="invalid_order_state",
            status_code=409,
        )

    needs_cold = (
        cold_chain_container
        if cold_chain_container is not None
        else any(line.medicine.cold_chain_required for line in locked.items.all())
    )
    if distributor is not None:
        if not distributor.is_active:
            raise StockOperationError(
                f"Distributor {distributor.code} is inactive.",
                code="inactive_distributor",
                status_code=409,
            )
        if needs_cold and not distributor.supports_cold_chain:
            raise StockOperationError(
                f"Distributor {distributor.code} lacks cold-chain fleet capability.",
                code="distributor_cold_chain_mismatch",
                status_code=409,
            )

    for line in locked.items.all():
        reservations = list(
            line.reservations.select_for_update()
            .select_related("batch", "inventory_item")
            .all()
        )
        for res in reservations:
            batch = MedicineBatch.objects.select_for_update().get(pk=res.batch_id)
            item = InventoryItem.objects.select_for_update().get(pk=res.inventory_item_id)
            qty = res.quantity_reserved

            item.reserved_quantity = max(0, item.reserved_quantity - qty)
            item.quantity_on_hand = max(0, item.quantity_on_hand - qty)
            item.save(update_fields=["reserved_quantity", "quantity_on_hand", "updated_at"])

            batch.quantity_remaining = max(0, batch.quantity_remaining - qty)
            if batch.quantity_remaining == 0:
                batch.status = BatchStatus.DEPLETED
            batch.save(update_fields=["quantity_remaining", "status", "updated_at"])

            StockTransaction.objects.create(
                inventory_item=item,
                medicine=line.medicine,
                warehouse=locked.warehouse,
                transaction_type=TransactionType.STOCK_OUT,
                quantity_delta=-qty,
                balance_after=item.quantity_on_hand,
                reference_number=shipment_number.strip().upper(),
                reason=(
                    f"Shipped {qty} units (Batch {batch.batch_number}) "
                    f"for {locked.order_number}"
                )[:255],
                performed_by=performed_by,
            )
            res.delete()

    locked.status = SalesOrderStatus.SHIPPED
    locked.save(update_fields=["status", "updated_at"])

    shipment = Shipment.objects.create(
        shipment_number=shipment_number.strip().upper(),
        sales_order=locked,
        warehouse=locked.warehouse,
        distributor=distributor,
        carrier_name=carrier_name or (distributor.name if distributor else "Fleet"),
        tracking_number=tracking_number.strip().upper(),
        status=ShipmentStatus.IN_TRANSIT,
        cold_chain_container=needs_cold,
        dispatched_by=performed_by,
        dispatched_at=timezone.now(),
        estimated_arrival=estimated_arrival,
        notes=notes,
    )
    emit_notification(
        title=f"Shipment dispatched: {shipment.shipment_number}",
        message=(
            f"Order {locked.order_number} shipped to {locked.customer.name} "
            f"via {carrier_name}."
        ),
        category=NotificationCategory.ORDER,
        severity=NotificationSeverity.INFO,
        target_role=RoleChoices.DISTRIBUTOR,
        reference_key=f"shipment:{shipment.id}",
    )
    DeliveryCheckpoint.objects.create(
        shipment=shipment,
        status=ShipmentStatus.IN_TRANSIT,
        location_name=locked.warehouse.name,
        notes=f"Dispatched via {carrier_name}",
        recorded_by=performed_by,
    )
    return shipment


@transaction.atomic
def update_delivery_status(
    shipment: Shipment,
    *,
    new_status: str,
    location_name: str,
    temperature_celsius: Decimal | None = None,
    notes: str = "",
    performed_by: User | None = None,
) -> Shipment:
    """Advance shipment delivery status and record a timestamped logistics checkpoint."""
    locked = Shipment.objects.select_for_update().select_related("sales_order").get(pk=shipment.pk)
    if locked.status == ShipmentStatus.CANCELLED:
        raise StockOperationError(
            "Cannot update tracking on a cancelled shipment.",
            code="shipment_cancelled",
            status_code=409,
        )

    locked.status = new_status
    update_fields = ["status", "updated_at"]
    if new_status == ShipmentStatus.DELIVERED and locked.delivered_at is None:
        locked.delivered_at = timezone.now()
        update_fields.append("delivered_at")
        locked.sales_order.status = SalesOrderStatus.DELIVERED
        locked.sales_order.save(update_fields=["status", "updated_at"])
    locked.save(update_fields=update_fields)

    DeliveryCheckpoint.objects.create(
        shipment=locked,
        status=new_status,
        location_name=location_name,
        temperature_celsius=temperature_celsius,
        notes=notes,
        recorded_by=performed_by,
    )

    if new_status == ShipmentStatus.DELAYED:
        emit_notification(
            title=f"Shipment delayed: {locked.shipment_number}",
            message=f"Consignment {locked.shipment_number} reported delayed at {location_name}.",
            category=NotificationCategory.ORDER,
            severity=NotificationSeverity.WARNING,
            target_role=RoleChoices.WAREHOUSE_MANAGER,
            reference_key=f"shipment-delay:{locked.id}:{location_name}",
        )
    return locked


@transaction.atomic
def assign_distributor_to_shipment(
    shipment: Shipment, *, distributor: Distributor
) -> Shipment:
    """Assign an active distributor to a shipment while validating cold-chain capability."""
    locked = Shipment.objects.select_for_update().get(pk=shipment.pk)
    if not distributor.is_active:
        raise StockOperationError(
            f"Distributor {distributor.code} is inactive.",
            code="inactive_distributor",
            status_code=409,
        )
    if locked.cold_chain_container and not distributor.supports_cold_chain:
        raise StockOperationError(
            f"Distributor {distributor.code} lacks cold-chain support for this shipment.",
            code="distributor_cold_chain_mismatch",
            status_code=409,
        )
    locked.distributor = distributor
    locked.carrier_name = distributor.name
    locked.save(update_fields=["distributor", "carrier_name", "updated_at"])
    return locked


@transaction.atomic
def cancel_sales_order(
    order: SalesOrder, *, reason: str = "", performed_by: User | None = None
) -> SalesOrder:
    """Cancel an unshipped SalesOrder and release any held FEFO reservations."""
    locked = SalesOrder.objects.select_for_update().get(pk=order.pk)
    if locked.status in (
        SalesOrderStatus.SHIPPED,
        SalesOrderStatus.DELIVERED,
        SalesOrderStatus.RETURNED,
    ):
        raise StockOperationError(
            f"Cannot cancel order {locked.order_number} after dispatch; submit a return instead.",
            code="cannot_cancel_shipped_order",
            status_code=409,
        )
    if locked.status == SalesOrderStatus.RESERVED:
        locked = release_order_reservation(locked, performed_by=performed_by)
    locked.status = SalesOrderStatus.CANCELLED
    if reason:
        locked.notes = f"{locked.notes}\nCancelled: {reason}".strip()
    locked.save(update_fields=["status", "notes", "updated_at"])
    return locked


@transaction.atomic
def process_order_return(
    *,
    return_number: str,
    sales_order: SalesOrder,
    batch: MedicineBatch,
    quantity_returned: int,
    condition: str,
    reason: str,
    performed_by: User | None = None,
) -> OrderReturn:
    """Process a customer return, restocking non-expired intact lots or quarantining defects."""
    if quantity_returned <= 0:
        raise StockOperationError("Returned quantity must be positive.", code="invalid_quantity")

    locked_order = (
        SalesOrder.objects.select_for_update()
        .select_related("warehouse")
        .prefetch_related("items")
        .get(pk=sales_order.pk)
    )
    if locked_order.status not in (
        SalesOrderStatus.SHIPPED,
        SalesOrderStatus.DELIVERED,
        SalesOrderStatus.RETURNED,
    ):
        raise StockOperationError(
            "Returns can only be recorded for shipped or delivered orders.",
            code="order_not_dispatched",
            status_code=409,
        )

    ordered_line = locked_order.items.filter(medicine_id=batch.medicine_id).first()
    if ordered_line is None or quantity_returned > ordered_line.quantity_ordered:
        raise StockOperationError(
            "Returned quantity or medicine does not match the original sales order.",
            code="return_line_mismatch",
            status_code=409,
        )

    locked_batch = MedicineBatch.objects.select_for_update().get(pk=batch.pk)
    normalized_number = return_number.strip().upper()
    can_restock = (
        condition == ReturnCondition.INTACT
        and not locked_batch.is_expired
        and locked_batch.status in (BatchStatus.ACTIVE, BatchStatus.DEPLETED)
    )

    if can_restock:
        locked_batch.quantity_remaining += quantity_returned
        locked_batch.status = BatchStatus.ACTIVE
        locked_batch.save(update_fields=["quantity_remaining", "status", "updated_at"])
        record_stock_entry(
            medicine=locked_batch.medicine,
            warehouse=locked_order.warehouse,
            location=locked_batch.location,
            quantity=quantity_returned,
            reference_number=normalized_number,
            idempotency_key=f"return-restock:{normalized_number}",
            reason=f"Customer return restock ({locked_order.order_number})",
            performed_by=performed_by,
        )
        ret_status = ReturnStatus.RESTOCKED
        restocked_flag = True
    else:
        ret_status = ReturnStatus.QUARANTINED
        restocked_flag = False
        emit_notification(
            title=f"Returned stock quarantined: {normalized_number}",
            message=(
                f"{quantity_returned} returned units of {locked_batch.batch_number} "
                f"marked {condition} and routed to quarantine."
            ),
            category=NotificationCategory.ORDER,
            severity=NotificationSeverity.WARNING,
            target_role=RoleChoices.QC_OFFICER,
            reference_key=f"return-quarantine:{normalized_number}",
        )

    locked_order.status = SalesOrderStatus.RETURNED
    locked_order.save(update_fields=["status", "updated_at"])

    return OrderReturn.objects.create(
        return_number=normalized_number,
        sales_order=locked_order,
        batch=locked_batch,
        quantity_returned=quantity_returned,
        condition=condition,
        status=ret_status,
        restocked=restocked_flag,
        reason=reason,
        inspected_by=performed_by,
    )


@transaction.atomic
def record_proof_of_delivery(
    *,
    shipment: Shipment,
    recipient_name: str,
    recipient_title: str = "",
    package_intact: bool = True,
    temperature_verified: bool = True,
    notes: str = "",
    performed_by: User | None = None,
) -> ProofOfDelivery:
    """Capture recipient POD sign-off, mark shipment delivered, and record digest."""
    locked = (
        Shipment.objects.select_for_update()
        .select_related("sales_order", "sales_order__customer")
        .get(pk=shipment.pk)
    )
    if locked.status == ShipmentStatus.CANCELLED:
        raise StockOperationError(
            "Cannot capture Proof of Delivery for a cancelled shipment.",
            code="shipment_cancelled",
            status_code=409,
        )
    if hasattr(locked, "proof_of_delivery"):
        raise StockOperationError(
            f"Proof of Delivery already recorded for {locked.shipment_number}.",
            code="pod_already_recorded",
            status_code=409,
        )

    now = timezone.now()
    digest_source = f"{locked.shipment_number}|{recipient_name.strip()}|{now.isoformat()}"
    signature_hash = hashlib.sha256(digest_source.encode("utf-8")).hexdigest()

    pod = ProofOfDelivery.objects.create(
        shipment=locked,
        recipient_name=recipient_name.strip(),
        recipient_title=recipient_title.strip(),
        signature_hash=signature_hash,
        package_intact=package_intact,
        temperature_verified=temperature_verified,
        delivered_at=now,
        recorded_by=performed_by,
        notes=notes,
    )

    locked.status = ShipmentStatus.DELIVERED
    locked.delivered_at = now
    locked.save(update_fields=["status", "delivered_at", "updated_at"])

    locked.sales_order.status = SalesOrderStatus.DELIVERED
    locked.sales_order.save(update_fields=["status", "updated_at"])

    DeliveryCheckpoint.objects.create(
        shipment=locked,
        status=ShipmentStatus.DELIVERED,
        location_name=locked.sales_order.customer.name,
        notes=f"Signed by {recipient_name} (POD digest {signature_hash[:12]})",
        recorded_by=performed_by,
    )
    return pod


def compute_distribution_analytics() -> dict[str, Any]:
    """Aggregate sales order pipeline, shipment SLA, cold-chain, and return KPIs."""
    orders = list(SalesOrder.objects.all())
    shipments = list(Shipment.objects.select_related("sales_order").all())
    returns_count = OrderReturn.objects.count()

    order_status_counts: dict[str, int] = {}
    total_order_value = Decimal("0.00")
    for so in orders:
        order_status_counts[so.status] = order_status_counts.get(so.status, 0) + 1
        if so.status != SalesOrderStatus.CANCELLED:
            total_order_value += so.total_amount

    shipment_status_counts: dict[str, int] = {}
    cold_chain_shipments = 0
    on_time_deliveries = 0
    delivered_with_eta = 0
    for shp in shipments:
        shipment_status_counts[shp.status] = shipment_status_counts.get(shp.status, 0) + 1
        if shp.cold_chain_container:
            cold_chain_shipments += 1
        if shp.status == ShipmentStatus.DELIVERED and shp.estimated_arrival and shp.delivered_at:
            delivered_with_eta += 1
            if shp.delivered_at.date() <= shp.estimated_arrival:
                on_time_deliveries += 1

    delivered_total = shipment_status_counts.get(ShipmentStatus.DELIVERED, 0)
    in_transit_total = (
        shipment_status_counts.get(ShipmentStatus.IN_TRANSIT, 0)
        + shipment_status_counts.get(ShipmentStatus.OUT_FOR_DELIVERY, 0)
    )
    on_time_rate = (
        round((on_time_deliveries / delivered_with_eta) * 100.0, 2)
        if delivered_with_eta > 0
        else 100.0
    )

    return {
        "total_orders": len(orders),
        "total_order_value": f"{total_order_value:.2f}",
        "order_status_breakdown": order_status_counts,
        "total_shipments": len(shipments),
        "in_transit_shipments": in_transit_total,
        "delivered_shipments": delivered_total,
        "cold_chain_shipments": cold_chain_shipments,
        "shipment_status_breakdown": shipment_status_counts,
        "on_time_delivery_rate_pct": on_time_rate,
        "returns_count": returns_count,
    }
