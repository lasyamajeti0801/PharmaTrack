"""Transactional batch lifecycle services (registration, expiry, quarantine, FEFO)."""

from __future__ import annotations

from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import RoleChoices, User
from apps.inventory.models import InventoryItem, Warehouse, WarehouseLocation
from apps.inventory.services import StockOperationError, record_stock_entry, record_stock_removal
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification
from apps.products.models import Medicine

from .models import (
    BatchStatus,
    DamageDisposalStatus,
    DamagedStockReport,
    ExpiryAlertConfig,
    MedicineBatch,
    MedicineRecall,
    RecallSeverity,
    RecallStatus,
)


@transaction.atomic
def register_batch(
    *,
    batch_number: str,
    medicine: Medicine,
    warehouse: Warehouse,
    manufacturing_date: date,
    expiry_date: date,
    initial_quantity: int,
    performed_by: User | None = None,
    location: WarehouseLocation | None = None,
    certificate_of_analysis: str = "",
) -> MedicineBatch:
    """Register a validated medicine batch and synchronize warehouse inventory."""
    batch = MedicineBatch.objects.create(
        batch_number=batch_number.strip().upper(),
        medicine=medicine,
        warehouse=warehouse,
        location=location,
        manufacturing_date=manufacturing_date,
        expiry_date=expiry_date,
        initial_quantity=initial_quantity,
        quantity_remaining=initial_quantity,
        status=BatchStatus.ACTIVE,
        certificate_of_analysis=certificate_of_analysis,
    )
    record_stock_entry(
        medicine=medicine,
        warehouse=warehouse,
        location=location,
        quantity=initial_quantity,
        reference_number=batch.batch_number,
        idempotency_key=f"batch-reg:{batch.batch_number}",
        reason=f"Batch registration {batch.batch_number}",
        performed_by=performed_by,
    )
    return batch


def scan_and_notify_expiring_batches() -> dict[str, int]:
    """Evaluate active batches against ExpiryAlertConfig rules and emit alerts."""
    today = date.today()
    configs = list(ExpiryAlertConfig.objects.filter(is_active=True).select_related("category"))
    category_rules = {c.category_id: c for c in configs if c.category_id is not None}
    global_rule = next((c for c in configs if c.category_id is None), None)

    batches = MedicineBatch.objects.filter(
        status=BatchStatus.ACTIVE,
        quantity_remaining__gt=0,
    ).select_related("medicine", "warehouse")

    alerts_emitted = 0
    scanned = 0
    for batch in batches:
        scanned += 1
        rule = category_rules.get(batch.medicine.category_id, global_rule)
        warn_days = rule.warning_days if rule else 60
        crit_days = rule.critical_days if rule else 15
        target_role = rule.notify_role if rule else RoleChoices.PHARMACIST

        days_left = (batch.expiry_date - today).days
        if days_left <= crit_days:
            severity = NotificationSeverity.CRITICAL
        elif days_left <= warn_days:
            severity = NotificationSeverity.WARNING
        else:
            continue

        emit_notification(
            title=f"Expiry alert ({batch.batch_number}): {batch.medicine.brand_name}",
            message=(
                f"Batch {batch.batch_number} in {batch.warehouse.code} expires on "
                f"{batch.expiry_date.isoformat()} ({days_left} days remaining)."
            ),
            category=NotificationCategory.EXPIRY,
            severity=severity,
            target_role=target_role,
            reference_key=f"expiry:{batch.id}:{severity}",
            metadata={
                "batch_id": str(batch.id),
                "batch_number": batch.batch_number,
                "days_left": days_left,
            },
        )
        alerts_emitted += 1

    return {"scanned_batches": scanned, "alerts_emitted": alerts_emitted}


@transaction.atomic
def quarantine_batch(
    batch: MedicineBatch,
    *,
    reason: str = "Expired or quality hold quarantine",
    performed_by: User | None = None,
    deduct_inventory: bool = True,
) -> MedicineBatch:
    """Quarantine a medicine batch and remove its unreserved units from active stock."""
    locked = MedicineBatch.objects.select_for_update().select_related(
        "medicine", "warehouse", "location"
    ).get(pk=batch.pk)
    if locked.status in (BatchStatus.QUARANTINED, BatchStatus.RECALLED):
        raise StockOperationError(
            f"Batch {locked.batch_number} is already {locked.status}.",
            code="already_quarantined",
            status_code=409,
        )

    if deduct_inventory and locked.quantity_remaining > 0:
        item = (
            InventoryItem.objects.select_for_update()
            .filter(
                medicine=locked.medicine,
                warehouse=locked.warehouse,
                location=locked.location,
            )
            .first()
        )
        deductible = min(locked.quantity_remaining, item.available_quantity) if item else 0
        if deductible > 0:
            record_stock_removal(
                medicine=locked.medicine,
                warehouse=locked.warehouse,
                location=locked.location,
                quantity=deductible,
                reference_number=locked.batch_number,
                idempotency_key=f"batch-quarantine:{locked.id}",
                reason=f"Quarantine: {reason}"[:255],
                performed_by=performed_by,
            )

    locked.status = BatchStatus.QUARANTINED
    locked.quarantine_reason = (reason or "Quarantined")[:255]
    locked.save(update_fields=["status", "quarantine_reason", "updated_at"])

    emit_notification(
        title=f"Batch quarantined: {locked.batch_number}",
        message=(
            f"Batch {locked.batch_number} ({locked.medicine.brand_name}, "
            f"{locked.quantity_remaining} units) was quarantined in {locked.warehouse.code}. "
            f"Reason: {locked.quarantine_reason}"
        ),
        category=NotificationCategory.EXPIRY,
        severity=NotificationSeverity.CRITICAL,
        target_role=RoleChoices.QC_OFFICER,
        reference_key=f"quarantine:{locked.id}",
        metadata={
            "batch_id": str(locked.id),
            "batch_number": locked.batch_number,
            "quantity_remaining": locked.quantity_remaining,
        },
    )
    return locked


def quarantine_expired_batches(*, performed_by: User | None = None) -> dict[str, Any]:
    """Identify all active expired batches and move them into quarantine."""
    expired_batches = list(
        MedicineBatch.objects.filter(
            status=BatchStatus.ACTIVE,
            expiry_date__lte=date.today(),
            quantity_remaining__gt=0,
        ).select_related("medicine", "warehouse", "location")
    )
    quarantined_numbers: list[str] = []
    for batch in expired_batches:
        quarantine_batch(
            batch,
            reason="Automatic quarantine: batch reached or passed expiry date",
            performed_by=performed_by,
        )
        quarantined_numbers.append(batch.batch_number)
    return {
        "quarantined_count": len(quarantined_numbers),
        "batch_numbers": quarantined_numbers,
    }


@transaction.atomic
def allocate_fefo(
    *,
    medicine: Medicine,
    warehouse: Warehouse,
    quantity: int,
    reference_number: str = "",
    idempotency_key: str | None = None,
    reason: str = "FEFO allocation",
    performed_by: User | None = None,
    commit: bool = True,
) -> dict[str, Any]:
    """Allocate units across active, non-expired batches ordered by earliest expiry."""
    if quantity <= 0:
        raise StockOperationError("Allocation quantity must be positive.", code="invalid_quantity")

    today = date.today()
    candidate_batches = list(
        MedicineBatch.objects.select_for_update()
        .select_related("location")
        .filter(
            medicine=medicine,
            warehouse=warehouse,
            status=BatchStatus.ACTIVE,
            quantity_remaining__gt=0,
            expiry_date__gt=today,
        )
        .order_by("expiry_date", "created_at")
    )

    total_available = sum(b.quantity_remaining for b in candidate_batches)
    if total_available < quantity:
        raise StockOperationError(
            f"Insufficient non-expired batch stock ({total_available} available, "
            f"{quantity} requested).",
            code="insufficient_fefo_stock",
            status_code=409,
        )

    remaining_needed = quantity
    allocations: list[dict[str, Any]] = []
    for batch in candidate_batches:
        if remaining_needed == 0:
            break
        take = min(remaining_needed, batch.quantity_remaining)
        after = batch.quantity_remaining - take

        if commit:
            item_key = f"{idempotency_key}:{batch.id}" if idempotency_key else None
            record_stock_removal(
                medicine=medicine,
                warehouse=warehouse,
                location=batch.location,
                quantity=take,
                reference_number=reference_number or batch.batch_number,
                idempotency_key=item_key,
                reason=f"{reason} (Batch {batch.batch_number})"[:255],
                performed_by=performed_by,
            )
            batch.quantity_remaining = after
            if after == 0:
                batch.status = BatchStatus.DEPLETED
            batch.save(update_fields=["quantity_remaining", "status", "updated_at"])

        allocations.append(
            {
                "batch_id": str(batch.id),
                "batch_number": batch.batch_number,
                "expiry_date": batch.expiry_date.isoformat(),
                "location_id": str(batch.location_id) if batch.location_id else None,
                "quantity_allocated": take,
                "remaining_after": after,
            }
        )
        remaining_needed -= take

    return {
        "medicine_id": str(medicine.id),
        "medicine_sku": medicine.sku,
        "warehouse_id": str(warehouse.id),
        "warehouse_code": warehouse.code,
        "requested_quantity": quantity,
        "allocated_quantity": quantity,
        "committed": commit,
        "allocations": allocations,
    }


@transaction.atomic
def issue_recall(
    *,
    recall_number: str,
    medicine: Medicine,
    reason: str,
    severity: str = RecallSeverity.CLASS_I,
    regulatory_authority: str = "",
    batches: list[MedicineBatch] | None = None,
    performed_by: User | None = None,
) -> MedicineRecall:
    """Create a medicine recall, immediately withdraw/reclassify affected batches, and alert."""
    normalized_number = recall_number.strip().upper()
    if batches:
        for batch in batches:
            if batch.medicine_id != medicine.id:
                raise StockOperationError(
                    f"Batch {batch.batch_number} does not belong to {medicine.sku}.",
                    code="batch_medicine_mismatch",
                    status_code=400,
                )
        target_batches = list(
            MedicineBatch.objects.select_for_update()
            .select_related("warehouse", "location")
            .filter(id__in=[b.id for b in batches])
        )
    else:
        target_batches = list(
            MedicineBatch.objects.select_for_update()
            .select_related("warehouse", "location")
            .filter(
                medicine=medicine,
                status__in=[BatchStatus.ACTIVE, BatchStatus.QUARANTINED, BatchStatus.EXPIRED],
            )
        )

    recall = MedicineRecall.objects.create(
        recall_number=normalized_number,
        medicine=medicine,
        severity=severity,
        status=RecallStatus.IN_PROGRESS if target_batches else RecallStatus.INITIATED,
        reason=reason,
        regulatory_authority=regulatory_authority,
        initiated_by=performed_by,
    )
    if target_batches:
        recall.batches.set(target_batches)

    for batch in target_batches:
        if batch.status == BatchStatus.ACTIVE and batch.quantity_remaining > 0:
            item = (
                InventoryItem.objects.select_for_update()
                .filter(
                    medicine=medicine,
                    warehouse=batch.warehouse,
                    location=batch.location,
                )
                .first()
            )
            deductible = min(batch.quantity_remaining, item.available_quantity) if item else 0
            if deductible > 0:
                record_stock_removal(
                    medicine=medicine,
                    warehouse=batch.warehouse,
                    location=batch.location,
                    quantity=deductible,
                    reference_number=normalized_number,
                    idempotency_key=f"recall:{recall.id}:batch:{batch.id}",
                    reason=f"Recall {normalized_number}: {reason}"[:255],
                    performed_by=performed_by,
                )
        batch.status = BatchStatus.RECALLED
        batch.quarantine_reason = f"RECALL {normalized_number}: {reason}"[:255]
        batch.save(update_fields=["status", "quarantine_reason", "updated_at"])

    batch_codes = ", ".join(b.batch_number for b in target_batches) or "all open lots"
    for role in (RoleChoices.QC_OFFICER, RoleChoices.PHARMACIST, RoleChoices.WAREHOUSE_MANAGER):
        emit_notification(
            title=f"URGENT RECALL {normalized_number}: {medicine.brand_name}",
            message=(
                f"{severity.upper()} recall issued for {medicine.brand_name} ({medicine.sku}) "
                f"covering {batch_codes}. Reason: {reason}"
            ),
            category=NotificationCategory.RECALL,
            severity=NotificationSeverity.CRITICAL,
            target_role=role,
            reference_key=f"recall:{recall.id}:{role}",
            metadata={
                "recall_id": str(recall.id),
                "recall_number": normalized_number,
                "batch_count": len(target_batches),
            },
        )
    return recall


def complete_recall(recall: MedicineRecall) -> MedicineRecall:
    """Mark a medicine recall workflow as completed."""
    recall.status = RecallStatus.COMPLETED
    recall.completed_at = timezone.now()
    recall.save(update_fields=["status", "completed_at", "updated_at"])
    return recall


@transaction.atomic
def report_damaged_stock(
    *,
    report_number: str,
    batch: MedicineBatch,
    quantity_damaged: int,
    cause: str,
    notes: str = "",
    performed_by: User | None = None,
) -> DamagedStockReport:
    """Log damaged batch quantity, deduct inventory when active, and notify QC."""
    if quantity_damaged <= 0:
        raise StockOperationError(
            "Damaged quantity must be positive.",
            code="invalid_quantity",
        )

    locked = (
        MedicineBatch.objects.select_for_update()
        .select_related("medicine", "warehouse", "location")
        .get(pk=batch.pk)
    )
    if quantity_damaged > locked.quantity_remaining:
        raise StockOperationError(
            f"Damaged quantity ({quantity_damaged}) exceeds batch remaining "
            f"({locked.quantity_remaining}).",
            code="exceeds_batch_quantity",
            status_code=409,
        )

    normalized_number = report_number.strip().upper()
    if locked.status == BatchStatus.ACTIVE:
        record_stock_removal(
            medicine=locked.medicine,
            warehouse=locked.warehouse,
            location=locked.location,
            quantity=quantity_damaged,
            reference_number=normalized_number,
            idempotency_key=f"damage:{normalized_number}",
            reason=f"Damaged stock ({cause}): {notes or normalized_number}"[:255],
            performed_by=performed_by,
        )

    locked.quantity_remaining -= quantity_damaged
    if locked.quantity_remaining == 0 and locked.status == BatchStatus.ACTIVE:
        locked.status = BatchStatus.DEPLETED
    locked.save(update_fields=["quantity_remaining", "status", "updated_at"])

    report = DamagedStockReport.objects.create(
        report_number=normalized_number,
        batch=locked,
        warehouse=locked.warehouse,
        quantity_damaged=quantity_damaged,
        cause=cause,
        notes=notes,
        reported_by=performed_by,
    )
    emit_notification(
        title=f"Damaged stock reported: {normalized_number}",
        message=(
            f"{quantity_damaged} units of batch {locked.batch_number} "
            f"({locked.medicine.brand_name}) reported damaged ({cause}) in {locked.warehouse.code}."
        ),
        category=NotificationCategory.SYSTEM,
        severity=NotificationSeverity.WARNING,
        target_role=RoleChoices.QC_OFFICER,
        reference_key=f"damage:{report.id}",
        metadata={
            "report_id": str(report.id),
            "batch_id": str(locked.id),
            "quantity_damaged": quantity_damaged,
        },
    )
    return report


def mark_damage_disposed(report: DamagedStockReport) -> DamagedStockReport:
    """Mark a damaged stock report as inspected and safely disposed."""
    report.disposal_status = DamageDisposalStatus.DISPOSED
    report.disposed_at = timezone.now()
    report.save(update_fields=["disposal_status", "disposed_at", "updated_at"])
    return report
