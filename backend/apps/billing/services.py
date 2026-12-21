"""Transactional billing, tax, discount, invoice, and payment services."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction

from apps.accounts.models import RoleChoices, User
from apps.inventory.services import StockOperationError
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification
from apps.orders.models import SalesOrder, SalesOrderStatus

from .models import (
    DiscountRule,
    DiscountType,
    Invoice,
    InvoiceItem,
    InvoiceStatus,
    PaymentMethod,
    PaymentStatus,
    PaymentTransaction,
    TaxRule,
)


@transaction.atomic
def apply_tax_to_invoice(invoice: Invoice, *, tax_rule: TaxRule) -> Invoice:
    """Calculate and apply a configurable TaxRule rate onto net invoice amount."""
    locked = Invoice.objects.select_for_update().get(pk=invoice.pk)
    if locked.status in (InvoiceStatus.PAID, InvoiceStatus.VOID):
        raise StockOperationError(
            f"Cannot modify tax on a '{locked.status}' invoice.",
            code="invoice_locked",
            status_code=409,
        )
    if not tax_rule.is_active:
        raise StockOperationError(
            f"Tax rule {tax_rule.code} is inactive.",
            code="inactive_tax_rule",
            status_code=409,
        )
    taxable_base = max(Decimal("0.00"), locked.subtotal_amount - locked.discount_amount)
    locked.tax_rule = tax_rule
    locked.tax_amount = ((taxable_base * tax_rule.rate_percentage) / Decimal("100.00")).quantize(
        Decimal("0.01")
    )
    locked.save(update_fields=["tax_rule", "tax_amount", "updated_at"])
    locked.recalculate_totals()
    return locked


@transaction.atomic
def apply_discount_to_invoice(invoice: Invoice, *, discount_rule: DiscountRule) -> Invoice:
    """Validate and apply a DiscountRule to an unpaid invoice and re-compute tax/totals."""
    locked = (
        Invoice.objects.select_for_update().select_related("tax_rule").get(pk=invoice.pk)
    )
    if locked.status in (InvoiceStatus.PAID, InvoiceStatus.VOID):
        raise StockOperationError(
            f"Cannot apply discount to a '{locked.status}' invoice.",
            code="invoice_locked",
            status_code=409,
        )
    if not discount_rule.is_active:
        raise StockOperationError(
            f"Discount rule {discount_rule.code} is inactive.",
            code="inactive_discount_rule",
            status_code=409,
        )
    today = date.today()
    if discount_rule.valid_from and today < discount_rule.valid_from:
        raise StockOperationError(
            "Discount code is not active yet.",
            code="discount_not_active",
            status_code=409,
        )
    if discount_rule.valid_until and today > discount_rule.valid_until:
        raise StockOperationError(
            "Discount code has expired.",
            code="discount_expired",
            status_code=409,
        )
    if locked.subtotal_amount < discount_rule.minimum_order_amount:
        raise StockOperationError(
            f"Subtotal (${locked.subtotal_amount}) is below minimum requirement "
            f"(${discount_rule.minimum_order_amount}).",
            code="minimum_order_not_met",
            status_code=409,
        )

    if discount_rule.discount_type == DiscountType.PERCENTAGE:
        discount = ((locked.subtotal_amount * discount_rule.value) / Decimal("100.00")).quantize(
            Decimal("0.01")
        )
    else:
        discount = discount_rule.value

    if discount_rule.max_discount_amount is not None:
        discount = min(discount, discount_rule.max_discount_amount)
    discount = min(discount, locked.subtotal_amount)

    locked.discount_rule = discount_rule
    locked.discount_amount = discount.quantize(Decimal("0.01"))
    if locked.tax_rule is not None and locked.tax_rule.is_active:
        taxable_base = max(Decimal("0.00"), locked.subtotal_amount - locked.discount_amount)
        locked.tax_amount = (
            (taxable_base * locked.tax_rule.rate_percentage) / Decimal("100.00")
        ).quantize(Decimal("0.01"))
    locked.save(update_fields=["discount_rule", "discount_amount", "tax_amount", "updated_at"])
    locked.recalculate_totals()
    return locked


@transaction.atomic
def generate_invoice_from_order(
    *,
    sales_order: SalesOrder,
    invoice_number: str | None = None,
    issue_date: date | None = None,
    due_date: date | None = None,
    tax_rule: TaxRule | None = None,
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
    if tax_rule is not None:
        invoice = apply_tax_to_invoice(invoice, tax_rule=tax_rule)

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


@transaction.atomic
def record_invoice_payment(
    *,
    transaction_reference: str,
    invoice: Invoice,
    amount: Decimal,
    payment_method: str = PaymentMethod.ACH,
    notes: str = "",
    performed_by: User | None = None,
) -> PaymentTransaction:
    """Record a customer invoice payment, update balance, and block overpayments."""
    if amount <= Decimal("0.00"):
        raise StockOperationError(
            "Payment amount must be greater than zero.",
            code="invalid_payment_amount",
        )

    locked = Invoice.objects.select_for_update().select_related("customer").get(pk=invoice.pk)
    if locked.status == InvoiceStatus.VOID:
        raise StockOperationError(
            f"Cannot record payment against voided invoice {locked.invoice_number}.",
            code="invoice_voided",
            status_code=409,
        )
    if locked.balance_due <= Decimal("0.00"):
        raise StockOperationError(
            f"Invoice {locked.invoice_number} is already paid in full.",
            code="invoice_already_paid",
            status_code=409,
        )
    if amount > locked.balance_due:
        raise StockOperationError(
            f"Payment (${amount}) exceeds remaining invoice balance (${locked.balance_due}).",
            code="overpayment_rejected",
            status_code=409,
        )

    txn = PaymentTransaction.objects.create(
        transaction_reference=transaction_reference.strip().upper(),
        invoice=locked,
        customer=locked.customer,
        amount=amount.quantize(Decimal("0.01")),
        payment_method=payment_method,
        status=PaymentStatus.COMPLETED,
        recorded_by=performed_by,
        notes=notes,
    )

    locked.amount_paid = (locked.amount_paid + txn.amount).quantize(Decimal("0.01"))
    locked.status = (
        InvoiceStatus.PAID
        if locked.amount_paid >= locked.total_amount
        else InvoiceStatus.PARTIALLY_PAID
    )
    locked.save(update_fields=["amount_paid", "status", "updated_at"])
    return txn
