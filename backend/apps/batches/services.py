"""Transactional batch lifecycle services (registration, expiry, quarantine, FEFO)."""

from __future__ import annotations

from datetime import date

from django.db import transaction

from apps.accounts.models import User
from apps.inventory.models import Warehouse, WarehouseLocation
from apps.inventory.services import record_stock_entry
from apps.products.models import Medicine

from .models import BatchStatus, MedicineBatch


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
