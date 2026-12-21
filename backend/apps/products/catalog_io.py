"""CSV import and export services for the pharmaceutical medicine catalog."""

from __future__ import annotations

import csv
import io
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import QuerySet

from .models import (
    DosageForm,
    Manufacturer,
    Medicine,
    MedicineCategory,
    StorageCondition,
)

CSV_COLUMNS = [
    "sku",
    "brand_name",
    "generic_name",
    "category_code",
    "manufacturer_code",
    "dosage_form_code",
    "strength",
    "unit_price",
    "reorder_level",
    "storage_condition",
    "is_active",
]


def export_medicines_csv(queryset: QuerySet[Medicine]) -> str:
    """Serialize medicines queryset to CSV text."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_COLUMNS)

    for med in queryset.select_related("category", "manufacturer", "dosage_form"):
        writer.writerow(
            [
                med.sku,
                med.brand_name,
                med.generic_name,
                med.category.code,
                med.manufacturer.code,
                med.dosage_form.code,
                med.strength,
                str(med.unit_price),
                med.reorder_level,
                med.storage_condition,
                "true" if med.is_active else "false",
            ]
        )
    return buffer.getvalue()


def import_medicines_csv(csv_text: str) -> dict[str, Any]:
    """Import medicine rows from CSV text with row-level validation."""
    reader = csv.DictReader(io.StringIO(csv_text))
    created = 0
    updated = 0
    errors: list[dict[str, Any]] = []

    categories = {c.code.upper(): c for c in MedicineCategory.objects.all()}
    manufacturers = {m.code.upper(): m for m in Manufacturer.objects.all()}
    dosages = {d.code.upper(): d for d in DosageForm.objects.all()}

    for row_num, row in enumerate(reader, start=2):
        sku = (row.get("sku") or "").strip().upper()
        if not sku:
            errors.append({"row": row_num, "error": "Missing required sku."})
            continue

        category = categories.get((row.get("category_code") or "").strip().upper())
        manufacturer = manufacturers.get((row.get("manufacturer_code") or "").strip().upper())
        dosage = dosages.get((row.get("dosage_form_code") or "").strip().upper())
        if not category or not manufacturer or not dosage:
            errors.append(
                {
                    "row": row_num,
                    "sku": sku,
                    "error": "Unknown category_code, manufacturer_code, or dosage_form_code.",
                }
            )
            continue

        try:
            unit_price = Decimal(str(row.get("unit_price", "0")).strip())
            reorder_level = int(str(row.get("reorder_level", "50")).strip() or "50")
        except (InvalidOperation, ValueError):
            errors.append({"row": row_num, "sku": sku, "error": "Invalid numeric field."})
            continue

        storage = (row.get("storage_condition") or StorageCondition.AMBIENT).strip().lower()
        is_active = str(row.get("is_active", "true")).strip().lower() in {"1", "true", "yes"}

        try:
            with transaction.atomic():
                _, was_created = Medicine.objects.update_or_create(
                    sku=sku,
                    defaults={
                        "brand_name": (row.get("brand_name") or "").strip(),
                        "generic_name": (row.get("generic_name") or "").strip(),
                        "category": category,
                        "manufacturer": manufacturer,
                        "dosage_form": dosage,
                        "strength": (row.get("strength") or "").strip(),
                        "unit_price": unit_price,
                        "reorder_level": reorder_level,
                        "storage_condition": storage,
                        "is_active": is_active,
                    },
                )
            if was_created:
                created += 1
            else:
                updated += 1
        except ValidationError as exc:
            errors.append({"row": row_num, "sku": sku, "error": str(exc)})

    return {"created": created, "updated": updated, "errors": errors}
