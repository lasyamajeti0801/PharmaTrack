"""Role-aware global search service spanning PharmaTrack supply chain domains."""

from __future__ import annotations

from typing import Any

from django.db.models import Q

from apps.accounts.models import RoleChoices, User
from apps.batches.models import MedicineBatch
from apps.billing.models import Invoice
from apps.inventory.models import Warehouse
from apps.orders.models import SalesOrder
from apps.procurement.models import PurchaseOrder, Supplier
from apps.products.models import Medicine

ROLE_SCOPE_MATRIX: dict[str, set[str]] = {
    "medicines": set(RoleChoices.values),
    "batches": {
        RoleChoices.SUPER_ADMIN,
        RoleChoices.AUDITOR,
        RoleChoices.PHARMACIST,
        RoleChoices.WAREHOUSE_MANAGER,
        RoleChoices.QC_OFFICER,
        RoleChoices.DISTRIBUTOR,
    },
    "warehouses": {
        RoleChoices.SUPER_ADMIN,
        RoleChoices.AUDITOR,
        RoleChoices.PHARMACIST,
        RoleChoices.WAREHOUSE_MANAGER,
        RoleChoices.QC_OFFICER,
        RoleChoices.DISTRIBUTOR,
        RoleChoices.FINANCE_MANAGER,
    },
    "suppliers": {
        RoleChoices.SUPER_ADMIN,
        RoleChoices.AUDITOR,
        RoleChoices.PHARMACIST,
        RoleChoices.WAREHOUSE_MANAGER,
        RoleChoices.FINANCE_MANAGER,
        RoleChoices.SUPPLIER,
        RoleChoices.QC_OFFICER,
    },
    "purchase_orders": {
        RoleChoices.SUPER_ADMIN,
        RoleChoices.AUDITOR,
        RoleChoices.PHARMACIST,
        RoleChoices.WAREHOUSE_MANAGER,
        RoleChoices.FINANCE_MANAGER,
        RoleChoices.SUPPLIER,
    },
    "sales_orders": {
        RoleChoices.SUPER_ADMIN,
        RoleChoices.AUDITOR,
        RoleChoices.PHARMACIST,
        RoleChoices.WAREHOUSE_MANAGER,
        RoleChoices.DISTRIBUTOR,
        RoleChoices.FINANCE_MANAGER,
    },
    "invoices": {
        RoleChoices.SUPER_ADMIN,
        RoleChoices.AUDITOR,
        RoleChoices.FINANCE_MANAGER,
    },
}


def execute_global_search(user: User, query: str, limit: int = 5) -> dict[str, Any]:
    """Query indexed supply chain records filtered by user's RBAC visibility."""
    q = query.strip()
    if len(q) < 2:
        return {
            "query": q,
            "total_results": 0,
            "counts_by_type": {},
            "results": [],
        }

    is_admin = bool(getattr(user, "is_superuser", False) or user.role == RoleChoices.SUPER_ADMIN)

    def can_view(entity: str) -> bool:
        return is_admin or user.role in ROLE_SCOPE_MATRIX.get(entity, set())

    results: list[dict[str, str]] = []
    counts: dict[str, int] = {}

    if can_view("medicines"):
        meds = Medicine.objects.filter(
            Q(sku__icontains=q)
            | Q(brand_name__icontains=q)
            | Q(generic_name__icontains=q)
            | Q(barcode__icontains=q)
        )[:limit]
        med_items = [
            {
                "id": str(m.id),
                "entity_type": "medicine",
                "title": f"{m.brand_name} ({m.sku})",
                "subtitle": f"{m.generic_name} {m.strength}",
                "route": "/medicines",
            }
            for m in meds
        ]
        counts["medicines"] = len(med_items)
        results.extend(med_items)

    if can_view("batches"):
        batches = MedicineBatch.objects.select_related("medicine").filter(
            Q(batch_number__icontains=q) | Q(medicine__sku__icontains=q)
        )[:limit]
        batch_items = [
            {
                "id": str(b.id),
                "entity_type": "batch",
                "title": f"Batch {b.batch_number}",
                "subtitle": f"{b.medicine.sku} · Exp {b.expiry_date}",
                "route": "/batches",
            }
            for b in batches
        ]
        counts["batches"] = len(batch_items)
        results.extend(batch_items)

    if can_view("warehouses"):
        whs = Warehouse.objects.filter(
            Q(code__icontains=q) | Q(name__icontains=q) | Q(city__icontains=q)
        )[:limit]
        wh_items = [
            {
                "id": str(w.id),
                "entity_type": "warehouse",
                "title": f"{w.code} — {w.name}",
                "subtitle": f"{w.city}, {w.state}",
                "route": "/warehouses",
            }
            for w in whs
        ]
        counts["warehouses"] = len(wh_items)
        results.extend(wh_items)

    if can_view("suppliers"):
        sups = Supplier.objects.filter(Q(code__icontains=q) | Q(name__icontains=q))[:limit]
        sup_items = [
            {
                "id": str(s.id),
                "entity_type": "supplier",
                "title": f"{s.code} — {s.name}",
                "subtitle": "Supplier directory",
                "route": "/suppliers",
            }
            for s in sups
        ]
        counts["suppliers"] = len(sup_items)
        results.extend(sup_items)

    if can_view("purchase_orders"):
        pos = PurchaseOrder.objects.select_related("supplier").filter(
            Q(po_number__icontains=q) | Q(supplier__name__icontains=q)
        )[:limit]
        po_items = [
            {
                "id": str(po.id),
                "entity_type": "purchase_order",
                "title": po.po_number,
                "subtitle": f"{po.supplier.name} ({po.status})",
                "route": "/procurement",
            }
            for po in pos
        ]
        counts["purchase_orders"] = len(po_items)
        results.extend(po_items)

    if can_view("sales_orders"):
        sos = SalesOrder.objects.select_related("customer").filter(
            Q(order_number__icontains=q) | Q(customer__name__icontains=q)
        )[:limit]
        so_items = [
            {
                "id": str(so.id),
                "entity_type": "sales_order",
                "title": so.order_number,
                "subtitle": f"{so.customer.name} ({so.status})",
                "route": "/orders",
            }
            for so in sos
        ]
        counts["sales_orders"] = len(so_items)
        results.extend(so_items)

    if can_view("invoices"):
        invs = Invoice.objects.select_related("customer").filter(
            Q(invoice_number__icontains=q) | Q(customer__name__icontains=q)
        )[:limit]
        inv_items = [
            {
                "id": str(inv.id),
                "entity_type": "invoice",
                "title": inv.invoice_number,
                "subtitle": f"{inv.customer.name} (${inv.total_amount})",
                "route": "/billing",
            }
            for inv in invs
        ]
        counts["invoices"] = len(inv_items)
        results.extend(inv_items)

    return {
        "query": q,
        "total_results": len(results),
        "counts_by_type": counts,
        "results": results,
    }
