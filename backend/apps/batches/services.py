"""Transactional batch lifecycle services (registration, expiry, quarantine, FEFO)."""

from __future__ import annotations

from datetime import date

from django.db import transaction

from apps.accounts.models import RoleChoices, User
from apps.inventory.models import Warehouse, WarehouseLocation
from apps.inventory.services import record_stock_entry
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification
from apps.products.models import Medicine

from .models import BatchStatus, ExpiryAlertConfig, MedicineBatch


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
