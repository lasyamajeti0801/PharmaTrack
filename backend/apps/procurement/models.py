"""Normalized database models for suppliers and procurement workflows."""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.batches.models import MedicineBatch
from apps.core.models import UUIDTimeStampedModel
from apps.inventory.models import Warehouse, WarehouseLocation
from apps.products.models import Medicine


class Supplier(UUIDTimeStampedModel):
    """Approved pharmaceutical supplier and compliance profile."""

    code = models.CharField(max_length=40, unique=True, db_index=True)
    name = models.CharField(max_length=180, db_index=True)
    license_number = models.CharField(max_length=80, unique=True)
    tax_id = models.CharField(max_length=64, blank=True)
    contact_person = models.CharField(max_length=120, blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, default="USA")
    payment_terms_days = models.PositiveIntegerField(default=30)
    lead_time_days = models.PositiveIntegerField(default=7)
    reliability_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("100.00"),
        validators=[MinValueValidator(Decimal("0.00")), MaxValueValidator(Decimal("100.00"))],
    )
    is_approved = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["is_active", "is_approved"]),
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class SupplierMedicine(UUIDTimeStampedModel):
    """Catalog pricing and lead-time contract between a supplier and medicine."""

    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.CASCADE,
        related_name="catalog_items",
    )
    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.CASCADE,
        related_name="supplier_offerings",
    )
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    minimum_order_quantity = models.PositiveIntegerField(default=1)
    lead_time_days = models.PositiveIntegerField(default=7)
    is_preferred = models.BooleanField(default=False)

    class Meta:
        ordering = ["supplier__name", "medicine__brand_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["supplier", "medicine"],
                name="uq_supplier_medicine_offering",
            ),
        ]

    def clean(self) -> None:
        if self.minimum_order_quantity < 1:
            raise ValidationError(
                {"minimum_order_quantity": "Minimum order quantity must be at least 1."}
            )

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.supplier.code} -> {self.medicine.sku} (${self.unit_cost})"


class RequisitionStatus(models.TextChoices):
    """Lifecycle status of an internal purchase requisition."""

    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    CONVERTED = "converted", "Converted to PO"


class PurchaseRequisition(UUIDTimeStampedModel):
    """Internal stock replenishment request prior to formal Purchase Order issuance."""

    requisition_number = models.CharField(max_length=64, unique=True, db_index=True)
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="purchase_requisitions",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_requisitions",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_requisitions",
    )
    status = models.CharField(
        max_length=24,
        choices=RequisitionStatus.choices,
        default=RequisitionStatus.DRAFT,
        db_index=True,
    )
    needed_by = models.DateField(null=True, blank=True)
    justification = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def total_estimated_cost(self) -> Decimal:
        """Sum estimated cost across requisition line items."""
        return sum((item.estimated_subtotal for item in self.items.all()), Decimal("0.00"))

    def __str__(self) -> str:
        return f"{self.requisition_number} ({self.status})"


class PurchaseRequisitionItem(UUIDTimeStampedModel):
    """Line item inside a PurchaseRequisition."""

    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.CASCADE,
        related_name="items",
    )
    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.PROTECT,
        related_name="requisition_items",
    )
    quantity_requested = models.PositiveIntegerField()
    estimated_unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["requisition", "medicine"],
                name="uq_requisition_medicine_line",
            ),
        ]

    @property
    def estimated_subtotal(self) -> Decimal:
        return self.estimated_unit_cost * self.quantity_requested

    def clean(self) -> None:
        if self.quantity_requested < 1:
            raise ValidationError({"quantity_requested": "Quantity must be at least 1."})

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return (
            f"{self.requisition.requisition_number}: "
            f"{self.medicine.sku} x {self.quantity_requested}"
        )


class PurchaseOrderStatus(models.TextChoices):
    """Lifecycle states of a supplier Purchase Order."""

    DRAFT = "draft", "Draft"
    PENDING_APPROVAL = "pending_approval", "Pending Approval"
    APPROVED = "approved", "Approved"
    ORDERED = "ordered", "Ordered"
    PARTIALLY_RECEIVED = "partially_received", "Partially Received"
    RECEIVED = "received", "Received"
    CANCELLED = "cancelled", "Cancelled"


class PurchaseOrder(UUIDTimeStampedModel):
    """Formal purchase order issued to an approved pharmaceutical supplier."""

    po_number = models.CharField(max_length=64, unique=True, db_index=True)
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="purchase_orders",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="purchase_orders",
    )
    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="purchase_orders",
    )
    status = models.CharField(
        max_length=24,
        choices=PurchaseOrderStatus.choices,
        default=PurchaseOrderStatus.DRAFT,
        db_index=True,
    )
    expected_delivery_date = models.DateField(null=True, blank=True)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_purchase_orders",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_purchase_orders",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["supplier", "status"]),
        ]

    def recalculate_total(self) -> Decimal:
        """Recalculate and persist order total across line items."""
        total = sum((item.line_total for item in self.items.all()), Decimal("0.00"))
        self.total_amount = total
        self.save(update_fields=["total_amount", "updated_at"])
        return total

    def __str__(self) -> str:
        return f"{self.po_number} -> {self.supplier.code} ({self.status})"


class PurchaseOrderItem(UUIDTimeStampedModel):
    """Line item ordered inside a PurchaseOrder."""

    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.CASCADE,
        related_name="items",
    )
    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.PROTECT,
        related_name="purchase_order_items",
    )
    quantity_ordered = models.PositiveIntegerField()
    quantity_received = models.PositiveIntegerField(default=0)
    unit_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["purchase_order", "medicine"],
                name="uq_po_medicine_line",
            ),
        ]

    @property
    def line_total(self) -> Decimal:
        return self.unit_cost * self.quantity_ordered

    @property
    def remaining_quantity(self) -> int:
        return max(0, self.quantity_ordered - self.quantity_received)

    def clean(self) -> None:
        if self.quantity_ordered < 1:
            raise ValidationError({"quantity_ordered": "Quantity ordered must be at least 1."})

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.purchase_order.po_number}: {self.medicine.sku} x {self.quantity_ordered}"


class GoodsReceiptStatus(models.TextChoices):
    """Inspection status of an incoming Goods Receipt."""

    RECEIVED = "received", "Received"
    QC_PASSED = "qc_passed", "QC Passed"
    DISCREPANCY = "discrepancy", "Discrepancy Noted"


class GoodsReceipt(UUIDTimeStampedModel):
    """Record of physical pharmaceutical stock received against a Purchase Order."""

    receipt_number = models.CharField(max_length=64, unique=True, db_index=True)
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.PROTECT,
        related_name="goods_receipts",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="goods_receipts",
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="goods_receipts",
    )
    received_date = models.DateField(auto_now_add=True)
    status = models.CharField(
        max_length=24,
        choices=GoodsReceiptStatus.choices,
        default=GoodsReceiptStatus.RECEIVED,
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.receipt_number} <- {self.purchase_order.po_number}"


class GoodsReceiptItem(UUIDTimeStampedModel):
    """Received lot details for a line item inside a GoodsReceipt."""

    goods_receipt = models.ForeignKey(
        GoodsReceipt,
        on_delete=models.CASCADE,
        related_name="items",
    )
    po_item = models.ForeignKey(
        PurchaseOrderItem,
        on_delete=models.PROTECT,
        related_name="receipt_items",
    )
    batch = models.OneToOneField(
        MedicineBatch,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="goods_receipt_item",
    )
    location = models.ForeignKey(
        WarehouseLocation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="goods_receipt_items",
    )
    quantity_received = models.PositiveIntegerField()
    batch_number = models.CharField(max_length=80)
    manufacturing_date = models.DateField()
    expiry_date = models.DateField()

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return (
            f"{self.goods_receipt.receipt_number}: "
            f"{self.batch_number} x {self.quantity_received}"
        )


class SupplierPaymentMethod(models.TextChoices):
    """Supported settlement channels for supplier disbursements."""

    WIRE_TRANSFER = "wire_transfer", "Wire Transfer"
    ACH = "ach", "ACH"
    CHECK = "check", "Check"
    LETTER_OF_CREDIT = "letter_of_credit", "Letter of Credit"


class SupplierPaymentStatus(models.TextChoices):
    """Processing status of a vendor payment disbursement."""

    PENDING = "pending", "Pending"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"


class SupplierPayment(UUIDTimeStampedModel):
    """Immutable financial disbursement record against a supplier Purchase Order."""

    payment_reference = models.CharField(max_length=64, unique=True, db_index=True)
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    payment_method = models.CharField(
        max_length=24,
        choices=SupplierPaymentMethod.choices,
        default=SupplierPaymentMethod.WIRE_TRANSFER,
    )
    status = models.CharField(
        max_length=24,
        choices=SupplierPaymentStatus.choices,
        default=SupplierPaymentStatus.COMPLETED,
    )
    paid_date = models.DateField(auto_now_add=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplier_payments",
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["supplier", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.payment_reference} -> {self.supplier.code} (${self.amount})"
