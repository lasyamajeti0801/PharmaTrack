"""Normalized relational models for invoicing, tax rules, discounts, and payments."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import UUIDTimeStampedModel
from apps.orders.models import PharmacyCustomer, SalesOrder
from apps.products.models import Medicine


class TaxRule(UUIDTimeStampedModel):
    """Configurable tax rate rule applied to pharmaceutical invoices."""

    code = models.CharField(max_length=40, unique=True, db_index=True)
    name = models.CharField(max_length=120)
    rate_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("50.00"))],
    )
    region = models.CharField(max_length=80, blank=True, default="US-DEFAULT")
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} ({self.rate_percentage}%)"


class DiscountType(models.TextChoices):
    """Supported discount calculation methods."""

    PERCENTAGE = "percentage", "Percentage"
    FIXED_AMOUNT = "fixed_amount", "Fixed Amount"


class DiscountRule(UUIDTimeStampedModel):
    """Promotional or contract volume discount rule for pharmacy invoices."""

    code = models.CharField(max_length=40, unique=True, db_index=True)
    name = models.CharField(max_length=120)
    discount_type = models.CharField(
        max_length=20,
        choices=DiscountType.choices,
        default=DiscountType.PERCENTAGE,
    )
    value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    minimum_order_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    max_discount_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )
    valid_from = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        suffix = "%" if self.discount_type == DiscountType.PERCENTAGE else " USD"
        return f"{self.code} ({self.value}{suffix})"


class InvoiceStatus(models.TextChoices):
    """Financial settlement states of a pharmaceutical customer invoice."""

    DRAFT = "draft", "Draft"
    ISSUED = "issued", "Issued"
    PARTIALLY_PAID = "partially_paid", "Partially Paid"
    PAID = "paid", "Paid"
    OVERDUE = "overdue", "Overdue"
    VOID = "void", "Void"


class Invoice(UUIDTimeStampedModel):
    """Financial invoice linked to a verified customer and optional sales order."""

    invoice_number = models.CharField(max_length=64, unique=True, db_index=True)
    sales_order = models.OneToOneField(
        SalesOrder,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="invoice",
    )
    customer = models.ForeignKey(
        PharmacyCustomer,
        on_delete=models.PROTECT,
        related_name="invoices",
    )
    tax_rule = models.ForeignKey(
        TaxRule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
    )
    discount_rule = models.ForeignKey(
        DiscountRule,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
    )
    issue_date = models.DateField(default=date.today)
    due_date = models.DateField(db_index=True)
    status = models.CharField(
        max_length=24,
        choices=InvoiceStatus.choices,
        default=InvoiceStatus.ISSUED,
        db_index=True,
    )
    subtotal_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    amount_paid = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="USD")
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-issue_date", "-created_at"]
        indexes = [
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["due_date", "status"]),
        ]

    @property
    def balance_due(self) -> Decimal:
        """Return outstanding receivable balance."""
        return max(Decimal("0.00"), self.total_amount - self.amount_paid)

    def recalculate_totals(self) -> Decimal:
        """Recompute invoice subtotal and net total from line items, discount, and tax."""
        subtotal = sum((line.line_total for line in self.items.all()), Decimal("0.00"))
        self.subtotal_amount = subtotal.quantize(Decimal("0.01"))
        net_after_discount = max(Decimal("0.00"), self.subtotal_amount - self.discount_amount)
        self.total_amount = (net_after_discount + self.tax_amount).quantize(Decimal("0.01"))
        self.save(update_fields=["subtotal_amount", "total_amount", "updated_at"])
        return self.total_amount

    def clean(self) -> None:
        if self.due_date < self.issue_date:
            raise ValidationError({"due_date": "Due date cannot be earlier than issue date."})

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.invoice_number} ({self.customer.code}: ${self.total_amount})"


class InvoiceItem(UUIDTimeStampedModel):
    """Billable pharmaceutical line item inside an Invoice."""

    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name="items",
    )
    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.PROTECT,
        related_name="invoice_items",
    )
    description = models.CharField(max_length=255)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    class Meta:
        ordering = ["created_at"]

    @property
    def line_total(self) -> Decimal:
        return (self.unit_price * self.quantity).quantize(Decimal("0.01"))

    def clean(self) -> None:
        if self.quantity < 1:
            raise ValidationError({"quantity": "Invoice line quantity must be at least 1."})

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.invoice.invoice_number}: {self.medicine.sku} x {self.quantity}"


class PaymentMethod(models.TextChoices):
    """Supported customer invoice settlement channels."""

    ACH = "ach", "ACH Bank Transfer"
    WIRE_TRANSFER = "wire_transfer", "Wire Transfer"
    CARD = "card", "Corporate Card"
    CHECK = "check", "Check"


class PaymentStatus(models.TextChoices):
    """Ledger state of an incoming invoice payment transaction."""

    PENDING = "pending", "Pending"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"
    REFUNDED = "refunded", "Refunded"


class PaymentTransaction(UUIDTimeStampedModel):
    """Immutable payment transaction settling an institutional customer Invoice."""

    transaction_reference = models.CharField(max_length=64, unique=True, db_index=True)
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    customer = models.ForeignKey(
        PharmacyCustomer,
        on_delete=models.PROTECT,
        related_name="payment_transactions",
    )
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    payment_method = models.CharField(
        max_length=24,
        choices=PaymentMethod.choices,
        default=PaymentMethod.ACH,
    )
    status = models.CharField(
        max_length=24,
        choices=PaymentStatus.choices,
        default=PaymentStatus.COMPLETED,
        db_index=True,
    )
    paid_at = models.DateField(default=date.today)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_payments",
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-paid_at", "-created_at"]
        indexes = [
            models.Index(fields=["customer", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.transaction_reference} -> {self.invoice.invoice_number} (${self.amount})"
