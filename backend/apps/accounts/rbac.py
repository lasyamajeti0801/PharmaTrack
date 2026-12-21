"""Canonical RBAC role-permission catalog and idempotent seeding utilities."""

from __future__ import annotations

from django.db import transaction

from .models import Permission, Role, RoleChoices

PERMISSION_CATALOG: list[tuple[str, str, str]] = [
    ("users.manage", "Manage users and role assignments", "accounts"),
    ("audit.view", "View authentication and system audit logs", "accounts"),
    ("medicines.view", "View pharmaceutical product catalog", "products"),
    ("medicines.manage", "Create and update medicines and barcodes", "products"),
    ("inventory.view", "View real-time stock and warehouse levels", "inventory"),
    (
        "inventory.manage",
        "Perform stock entries, removals, transfers, and adjustments",
        "inventory",
    ),
    ("batches.manage", "Register batches, quarantine expired stock, and manage recalls", "batches"),
    ("qc.manage", "Monitor cold-chain logs and quality inspections", "quality"),
    (
        "procurement.manage",
        "Manage suppliers, purchase requisitions, POs, and receipts",
        "procurement",
    ),
    ("orders.manage", "Manage customer sales orders and stock reservations", "orders"),
    ("shipments.manage", "Manage distributor dispatch and proof of delivery", "distribution"),
    ("billing.manage", "Manage invoices, taxes, discounts, and payments", "finance"),
    ("finance.reports", "View revenue, receivables, and payables reports", "finance"),
    ("analytics.view", "View AI demand forecasts and anomaly alerts", "analytics"),
]

ROLE_MATRIX: dict[str, tuple[str, list[str]]] = {
    RoleChoices.SUPER_ADMIN: (
        "Super Admin",
        [code for code, _, _ in PERMISSION_CATALOG],
    ),
    RoleChoices.PHARMACIST: (
        "Pharmacist",
        [
            "medicines.view",
            "medicines.manage",
            "inventory.view",
            "batches.manage",
            "orders.manage",
            "analytics.view",
        ],
    ),
    RoleChoices.WAREHOUSE_MANAGER: (
        "Warehouse Manager",
        [
            "medicines.view",
            "inventory.view",
            "inventory.manage",
            "batches.manage",
            "qc.manage",
            "procurement.manage",
            "orders.manage",
            "shipments.manage",
            "analytics.view",
        ],
    ),
    RoleChoices.SUPPLIER: (
        "Supplier",
        ["medicines.view", "procurement.manage", "billing.manage"],
    ),
    RoleChoices.DISTRIBUTOR: (
        "Distributor",
        ["orders.manage", "shipments.manage", "billing.manage"],
    ),
    RoleChoices.FINANCE_MANAGER: (
        "Finance Manager",
        ["procurement.manage", "billing.manage", "finance.reports", "analytics.view"],
    ),
    RoleChoices.QC_OFFICER: (
        "Quality Control Officer",
        ["medicines.view", "inventory.view", "batches.manage", "qc.manage"],
    ),
    RoleChoices.AUDITOR: (
        "Auditor",
        ["audit.view", "medicines.view", "inventory.view", "finance.reports", "analytics.view"],
    ),
}


@transaction.atomic
def seed_roles_and_permissions() -> dict[str, int]:
    """Idempotently create or update all 8 roles and canonical permissions."""
    perm_map: dict[str, Permission] = {}
    for code, name, module in PERMISSION_CATALOG:
        perm, _ = Permission.objects.update_or_create(
            code=code,
            defaults={"name": name, "module": module},
        )
        perm_map[code] = perm

    for slug, (display_name, codes) in ROLE_MATRIX.items():
        role, _ = Role.objects.update_or_create(
            slug=slug,
            defaults={"display_name": display_name},
        )
        role.permissions.set([perm_map[c] for c in codes])

    return {"permissions": len(perm_map), "roles": len(ROLE_MATRIX)}
