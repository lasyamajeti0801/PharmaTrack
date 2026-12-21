"""Transactional billing, tax, discount, invoice, and payment services."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db import transaction

from apps.accounts.models import RoleChoices, User
from apps.inventory.services import StockOperationError
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification
from apps.orders.models import SalesOrder, SalesOrderStatus
from apps.procurement.models import (
    PurchaseOrder,
    PurchaseOrderStatus,
    SupplierPayment,
    SupplierPaymentStatus,
)
from apps.procurement.services import record_supplier_payment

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


def flag_overdue_invoices() -> dict[str, Any]:
    """Identify past-due open invoices, mark them OVERDUE, and notify Finance."""
    today = date.today()
    past_due = list(
        Invoice.objects.filter(
            due_date__lt=today,
            status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID],
        ).select_related("customer")
    )
    flagged: list[str] = []
    for inv in past_due:
        if inv.balance_due <= Decimal("0.00"):
            continue
        inv.status = InvoiceStatus.OVERDUE
        inv.save(update_fields=["status", "updated_at"])
        flagged.append(inv.invoice_number)
        emit_notification(
            title=f"Invoice overdue: {inv.invoice_number}",
            message=(
                f"{inv.customer.name} invoice {inv.invoice_number} "
                f"(${inv.balance_due} balance) passed due date {inv.due_date.isoformat()}."
            ),
            category=NotificationCategory.SYSTEM,
            severity=NotificationSeverity.WARNING,
            target_role=RoleChoices.FINANCE_MANAGER,
            reference_key=f"overdue-invoice:{inv.id}",
        )
    return {"flagged_count": len(flagged), "invoice_numbers": flagged}


def compute_accounts_receivable_aging() -> dict[str, Any]:
    """Compute accounts receivable aging buckets and per-customer balances."""
    today = date.today()
    open_invoices = list(
        Invoice.objects.filter(
            status__in=[
                InvoiceStatus.ISSUED,
                InvoiceStatus.PARTIALLY_PAID,
                InvoiceStatus.OVERDUE,
            ]
        ).select_related("customer")
    )

    buckets: dict[str, Decimal] = {
        "current": Decimal("0.00"),
        "1_30_days": Decimal("0.00"),
        "31_60_days": Decimal("0.00"),
        "61_plus_days": Decimal("0.00"),
    }
    by_customer: dict[str, dict[str, Any]] = {}
    total_receivable = Decimal("0.00")
    overdue_total = Decimal("0.00")

    for inv in open_invoices:
        bal = inv.balance_due
        if bal <= Decimal("0.00"):
            continue
        total_receivable += bal
        days_past = (today - inv.due_date).days
        if days_past <= 0:
            buckets["current"] += bal
        elif days_past <= 30:
            buckets["1_30_days"] += bal
            overdue_total += bal
        elif days_past <= 60:
            buckets["31_60_days"] += bal
            overdue_total += bal
        else:
            buckets["61_plus_days"] += bal
            overdue_total += bal

        entry = by_customer.setdefault(
            inv.customer.code,
            {
                "customer_id": str(inv.customer_id),
                "customer_code": inv.customer.code,
                "customer_name": inv.customer.name,
                "open_invoices": 0,
                "balance_due": Decimal("0.00"),
            },
        )
        entry["open_invoices"] += 1
        entry["balance_due"] += bal

    customer_rows = [
        {**row, "balance_due": f"{row['balance_due']:.2f}"}
        for row in sorted(by_customer.values(), key=lambda x: x["balance_due"], reverse=True)
    ]
    return {
        "total_receivable": f"{total_receivable:.2f}",
        "overdue_receivable": f"{overdue_total:.2f}",
        "open_invoice_count": len(open_invoices),
        "aging_buckets": {k: f"{v:.2f}" for k, v in buckets.items()},
        "customers": customer_rows,
    }


def compute_supplier_payables() -> dict[str, Any]:
    """Compute open supplier Purchase Order payables and overdue liabilities."""
    today = date.today()
    active_pos = list(
        PurchaseOrder.objects.filter(
            status__in=[
                PurchaseOrderStatus.APPROVED,
                PurchaseOrderStatus.ORDERED,
                PurchaseOrderStatus.PARTIALLY_RECEIVED,
                PurchaseOrderStatus.RECEIVED,
            ]
        )
        .select_related("supplier")
        .prefetch_related("payments")
    )

    total_payable = Decimal("0.00")
    overdue_payable = Decimal("0.00")
    payables_rows: list[dict[str, Any]] = []

    for po in active_pos:
        paid = sum(
            (p.amount for p in po.payments.all() if p.status == SupplierPaymentStatus.COMPLETED),
            Decimal("0.00"),
        )
        balance = max(Decimal("0.00"), po.total_amount - paid)
        if balance <= Decimal("0.00"):
            continue

        base_date = po.approved_at.date() if po.approved_at else po.created_at.date()
        due_date = base_date + timedelta(days=po.supplier.payment_terms_days)
        is_overdue = today > due_date

        total_payable += balance
        if is_overdue:
            overdue_payable += balance

        payables_rows.append(
            {
                "purchase_order_id": str(po.id),
                "po_number": po.po_number,
                "supplier_id": str(po.supplier_id),
                "supplier_code": po.supplier.code,
                "supplier_name": po.supplier.name,
                "po_status": po.status,
                "total_amount": f"{po.total_amount:.2f}",
                "paid_amount": f"{paid:.2f}",
                "balance_due": f"{balance:.2f}",
                "due_date": due_date.isoformat(),
                "is_overdue": is_overdue,
            }
        )

    return {
        "total_payable": f"{total_payable:.2f}",
        "overdue_payable": f"{overdue_payable:.2f}",
        "open_po_count": len(payables_rows),
        "payables": payables_rows,
    }


def settle_supplier_payable(
    *,
    payment_reference: str,
    purchase_order: PurchaseOrder,
    amount: Decimal,
    payment_method: str,
    notes: str = "",
    performed_by: User | None = None,
) -> SupplierPayment:
    """Record a supplier payable settlement through procurement payment validation."""
    return record_supplier_payment(
        payment_reference=payment_reference,
        purchase_order=purchase_order,
        amount=amount,
        payment_method=payment_method,
        notes=notes,
        performed_by=performed_by,
    )


def compute_revenue_analytics() -> dict[str, Any]:
    """Compute billed revenue, cash collected, net margin, top medicines, and monthly series."""
    invoices = list(
        Invoice.objects.exclude(status__in=[InvoiceStatus.VOID, InvoiceStatus.DRAFT])
        .select_related("customer")
        .prefetch_related("items", "items__medicine")
    )
    procurement_spend = sum(
        (
            po.total_amount
            for po in PurchaseOrder.objects.exclude(status=PurchaseOrderStatus.CANCELLED)
        ),
        Decimal("0.00"),
    )

    gross_billed = Decimal("0.00")
    collected_revenue = Decimal("0.00")
    total_discounts = Decimal("0.00")
    total_tax = Decimal("0.00")
    monthly_series: dict[str, dict[str, Decimal]] = {}
    medicine_rev: dict[str, dict[str, Any]] = {}

    for inv in invoices:
        gross_billed += inv.total_amount
        collected_revenue += inv.amount_paid
        total_discounts += inv.discount_amount
        total_tax += inv.tax_amount

        month_key = inv.issue_date.strftime("%Y-%m")
        m_bucket = monthly_series.setdefault(
            month_key, {"billed": Decimal("0.00"), "collected": Decimal("0.00")}
        )
        m_bucket["billed"] += inv.total_amount
        m_bucket["collected"] += inv.amount_paid

        for line in inv.items.all():
            med_entry = medicine_rev.setdefault(
                line.medicine.sku,
                {
                    "sku": line.medicine.sku,
                    "brand_name": line.medicine.brand_name,
                    "units_billed": 0,
                    "revenue": Decimal("0.00"),
                },
            )
            med_entry["units_billed"] += line.quantity
            med_entry["revenue"] += line.line_total

    top_medicines = [
        {**row, "revenue": f"{row['revenue']:.2f}"}
        for row in sorted(medicine_rev.values(), key=lambda r: r["revenue"], reverse=True)[:5]
    ]
    monthly_trend = [
        {
            "month": month,
            "billed": f"{vals['billed']:.2f}",
            "collected": f"{vals['collected']:.2f}",
        }
        for month, vals in sorted(monthly_series.items())
    ]

    collection_rate = (
        round(float((collected_revenue / gross_billed) * Decimal("100.0")), 2)
        if gross_billed > Decimal("0.00")
        else 0.0
    )

    return {
        "invoice_count": len(invoices),
        "gross_billed": f"{gross_billed:.2f}",
        "collected_revenue": f"{collected_revenue:.2f}",
        "outstanding_receivables": f"{max(Decimal('0.00'), gross_billed - collected_revenue):.2f}",
        "total_discounts": f"{total_discounts:.2f}",
        "total_tax": f"{total_tax:.2f}",
        "procurement_spend": f"{procurement_spend:.2f}",
        "net_operating_cashflow": f"{(collected_revenue - procurement_spend):.2f}",
        "collection_rate_pct": collection_rate,
        "monthly_trend": monthly_trend,
        "top_medicines": top_medicines,
    }
