"""Transactional billing, tax, discount, invoice, and payment services."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction

from apps.accounts.models import RoleChoices
from apps.inventory.services import StockOperationError
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification
from apps.orders.models import SalesOrder, SalesOrderStatus

from .models import Invoice, InvoiceItem, InvoiceStatus


@transaction.atomic
def generate_invoice_from_order(
    *,
    sales_order: SalesOrder,
    invoice_number: str | None = None,
    issue_date: date | None = None,
    due_date: date | None = None,
    notes: str = "",
) -> Invoice:
    """Automatically generate an itemized Invoice from an approved or fulfilled SalesOrder."""
    locked_order = (
        SalesOrder.objects.select_for_update()
        .select_related("customer")
        .prefetch_related("items", "items__medicine")
        .get(pk=sales_order.pk)
    )
    if locked_order.status in (SalesOrderStatus.DRAFT, SalesOrderStatus.CANCELLED):
        raise StockOperationError(
            f"Cannot generate invoice for '{locked_order.status}' sales order.",
            code="invalid_order_state",
            status_code=409,
        )
    if hasattr(locked_order, "invoice"):
        raise StockOperationError(
            f"Invoice already generated for order {locked_order.order_number}.",
            code="invoice_already_exists",
            status_code=409,
        )

    eff_issue = issue_date or date.today()
    eff_due = due_date or (eff_issue + timedelta(days=locked_order.customer.payment_terms_days))
    inv_num = (invoice_number or f"INV-{locked_order.order_number}").strip().upper()

    invoice = Invoice.objects.create(
        invoice_number=inv_num,
        sales_order=locked_order,
        customer=locked_order.customer,
        issue_date=eff_issue,
        due_date=eff_due,
        status=InvoiceStatus.ISSUED,
        notes=notes,
    )
    for line in locked_order.items.all():
        InvoiceItem.objects.create(
            invoice=invoice,
            medicine=line.medicine,
            description=f"{line.medicine.brand_name} ({line.medicine.strength})",
            quantity=line.quantity_ordered,
            unit_price=line.unit_price,
        )
    invoice.recalculate_totals()

    emit_notification(
        title=f"Invoice generated: {invoice.invoice_number}",
        message=(
            f"Invoice {invoice.invoice_number} for {locked_order.customer.name} "
            f"(${invoice.total_amount}) due {eff_due.isoformat()}."
        ),
        category=NotificationCategory.SYSTEM,
        severity=NotificationSeverity.INFO,
        target_role=RoleChoices.FINANCE_MANAGER,
        reference_key=f"invoice:{invoice.id}",
    )
    return invoice


@transaction.atomic
def void_invoice(invoice: Invoice, *, reason: str = "") -> Invoice:
    """Void an unpaid invoice."""
    locked = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if locked.amount_paid > Decimal("0.00"):
        raise StockOperationError(
            "Cannot void an invoice that already has recorded payments.",
            code="invoice_has_payments",
            status_code=409,
        )
    locked.status = InvoiceStatus.VOID
    if reason:
        locked.notes = f"{locked.notes}\nVoided: {reason}".strip()
    locked.save(update_fields=["status", "notes", "updated_at"])
    return locked
