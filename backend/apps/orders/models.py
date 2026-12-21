"""Normalized relational models for pharmacy customers, sales orders, and distribution."""

from __future__ import annotations

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from apps.batches.models import MedicineBatch
from apps.core.models import UUIDTimeStampedModel
from apps.inventory.models import InventoryItem, Warehouse
from apps.products.models import Medicine


class CustomerType(models.TextChoices):
    """Institutional B2B pharmacy customer classifications (no patient records)."""

    RETAIL_PHARMACY = "retail_pharmacy", "Retail Pharmacy"
    HOSPITAL_PHARMACY = "hospital_pharmacy", "Hospital Pharmacy"
    CLINIC = "clinic", "Clinic Dispensary"
    WHOLESALER = "wholesaler", "Regional Wholesaler"


class PharmacyCustomer(UUIDTimeStampedModel):
    """Licensed institutional pharmacy or hospital customer account."""

    code = models.CharField(max_length=40, unique=True, db_index=True)
    name = models.CharField(max_length=180, db_index=True)
    customer_type = models.CharField(
        max_length=24,
        choices=CustomerType.choices,
        default=CustomerType.RETAIL_PHARMACY,
    )
    pharmacy_license = models.CharField(max_length=80, unique=True)
    contact_person = models.CharField(max_length=120, blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=64, blank=True)
    country = models.CharField(max_length=100, default="USA")
    credit_limit = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("25000.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    payment_terms_days = models.PositiveIntegerField(default=30)
    is_verified = models.BooleanField(default=False, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["is_active", "is_verified"]),
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class SalesOrderStatus(models.TextChoices):
    """Lifecycle states of an institutional pharmaceutical sales order."""

    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    APPROVED = "approved", "Approved"
    RESERVED = "reserved", "Stock Reserved"
    SHIPPED = "shipped", "Shipped"
    DELIVERED = "delivered", "Delivered"
    CANCELLED = "cancelled", "Cancelled"
    RETURNED = "returned", "Returned"


class SalesOrder(UUIDTimeStampedModel):
    """Sales distribution order placed by a verified institutional pharmacy customer."""

    order_number = models.CharField(max_length=64, unique=True, db_index=True)
    customer = models.ForeignKey(
        PharmacyCustomer,
        on_delete=models.PROTECT,
        related_name="sales_orders",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="sales_orders",
    )
    status = models.CharField(
        max_length=24,
        choices=SalesOrderStatus.choices,
        default=SalesOrderStatus.DRAFT,
        db_index=True,
    )
    requested_delivery_date = models.DateField(null=True, blank=True)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"))
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_sales_orders",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_sales_orders",
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["customer", "status"]),
            models.Index(fields=["warehouse", "status"]),
        ]

    def recalculate_total(self) -> Decimal:
        """Compute and persist total sales amount across line items."""
        total = sum((item.line_total for item in self.items.all()), Decimal("0.00"))
        self.total_amount = total
        self.save(update_fields=["total_amount", "updated_at"])
        return total

    def __str__(self) -> str:
        return f"{self.order_number} -> {self.customer.code} ({self.status})"


class SalesOrderItem(UUIDTimeStampedModel):
    """Line item inside a pharmaceutical SalesOrder."""

    sales_order = models.ForeignKey(
        SalesOrder,
        on_delete=models.CASCADE,
        related_name="items",
    )
    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.PROTECT,
        related_name="sales_order_items",
    )
    quantity_ordered = models.PositiveIntegerField()
    quantity_reserved = models.PositiveIntegerField(default=0)
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["sales_order", "medicine"],
                name="uq_sales_order_medicine_line",
            ),
        ]

    @property
    def line_total(self) -> Decimal:
        return self.unit_price * self.quantity_ordered

    def clean(self) -> None:
        if self.quantity_ordered < 1:
            raise ValidationError({"quantity_ordered": "Ordered quantity must be at least 1."})

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.sales_order.order_number}: {self.medicine.sku} x {self.quantity_ordered}"


class OrderBatchReservation(UUIDTimeStampedModel):
    """Links reserved warehouse inventory and FEFO medicine lots to a SalesOrderItem."""

    sales_order_item = models.ForeignKey(
        SalesOrderItem,
        on_delete=models.CASCADE,
        related_name="reservations",
    )
    batch = models.ForeignKey(
        MedicineBatch,
        on_delete=models.PROTECT,
        related_name="order_reservations",
    )
    inventory_item = models.ForeignKey(
        InventoryItem,
        on_delete=models.PROTECT,
        related_name="order_reservations",
    )
    quantity_reserved = models.PositiveIntegerField()

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return (
            f"{self.sales_order_item.sales_order.order_number}: "
            f"{self.batch.batch_number} x {self.quantity_reserved}"
        )


class Distributor(UUIDTimeStampedModel):
    """Authorized logistics partner distributing pharmaceutical shipments."""

    code = models.CharField(max_length=40, unique=True, db_index=True)
    name = models.CharField(max_length=180, db_index=True)
    license_number = models.CharField(max_length=80, unique=True)
    contact_person = models.CharField(max_length=120, blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    coverage_region = models.CharField(max_length=160, blank=True)
    supports_cold_chain = models.BooleanField(default=False)
    fleet_size = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class ShipmentStatus(models.TextChoices):
    """Distribution logistics states for pharmaceutical shipments."""

    PENDING = "pending", "Pending Dispatch"
    PACKED = "packed", "Packed"
    IN_TRANSIT = "in_transit", "In Transit"
    OUT_FOR_DELIVERY = "out_for_delivery", "Out for Delivery"
    DELIVERED = "delivered", "Delivered"
    DELAYED = "delayed", "Delayed"
    CANCELLED = "cancelled", "Cancelled"


class Shipment(UUIDTimeStampedModel):
    """Physical outbound consignment fulfilling a verified pharmaceutical SalesOrder."""

    shipment_number = models.CharField(max_length=64, unique=True, db_index=True)
    sales_order = models.ForeignKey(
        SalesOrder,
        on_delete=models.PROTECT,
        related_name="shipments",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="shipments",
    )
    distributor = models.ForeignKey(
        Distributor,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="shipments",
    )
    carrier_name = models.CharField(max_length=120)
    tracking_number = models.CharField(max_length=80, blank=True, db_index=True)
    status = models.CharField(
        max_length=24,
        choices=ShipmentStatus.choices,
        default=ShipmentStatus.IN_TRANSIT,
        db_index=True,
    )
    cold_chain_container = models.BooleanField(default=False)
    dispatched_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dispatched_shipments",
    )
    dispatched_at = models.DateTimeField(null=True, blank=True)
    estimated_arrival = models.DateField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.shipment_number} ({self.sales_order.order_number}: {self.status})"


class DeliveryCheckpoint(UUIDTimeStampedModel):
    """Timestamped logistics checkpoint along a shipment's delivery route."""

    shipment = models.ForeignKey(
        Shipment,
        on_delete=models.CASCADE,
        related_name="checkpoints",
    )
    status = models.CharField(
        max_length=24,
        choices=ShipmentStatus.choices,
    )
    location_name = models.CharField(max_length=160)
    temperature_celsius = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    notes = models.CharField(max_length=255, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="delivery_checkpoints",
    )

    class Meta:
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"{self.shipment.shipment_number} -> {self.status} @ {self.location_name}"


class ReturnCondition(models.TextChoices):
    """Inspection condition for returned pharmaceutical units."""

    INTACT = "intact", "Intact & Unopened"
    DAMAGED = "damaged", "Damaged Packaging"
    EXPIRED = "expired", "Expired / Near-Expiry"


class ReturnStatus(models.TextChoices):
    """Disposition outcomes for returned pharmaceutical goods."""

    REQUESTED = "requested", "Requested"
    RESTOCKED = "restocked", "Restocked to Inventory"
    QUARANTINED = "quarantined", "Quarantined for Disposal"
    REJECTED = "rejected", "Rejected"


class OrderReturn(UUIDTimeStampedModel):
    """Customer return workflow for dispatched or delivered pharmaceutical orders."""

    return_number = models.CharField(max_length=64, unique=True, db_index=True)
    sales_order = models.ForeignKey(
        SalesOrder,
        on_delete=models.PROTECT,
        related_name="returns",
    )
    batch = models.ForeignKey(
        MedicineBatch,
        on_delete=models.PROTECT,
        related_name="order_returns",
    )
    quantity_returned = models.PositiveIntegerField()
    condition = models.CharField(
        max_length=24,
        choices=ReturnCondition.choices,
        default=ReturnCondition.INTACT,
    )
    status = models.CharField(
        max_length=24,
        choices=ReturnStatus.choices,
        default=ReturnStatus.REQUESTED,
        db_index=True,
    )
    restocked = models.BooleanField(default=False)
    reason = models.TextField()
    inspected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inspected_returns",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.return_number} ({self.sales_order.order_number}: {self.status})"


class ProofOfDelivery(UUIDTimeStampedModel):
    """Tamper-evident electronic delivery sign-off for a dispatched pharmaceutical Shipment."""

    shipment = models.OneToOneField(
        Shipment,
        on_delete=models.CASCADE,
        related_name="proof_of_delivery",
    )
    recipient_name = models.CharField(max_length=140)
    recipient_title = models.CharField(max_length=120, blank=True)
    signature_hash = models.CharField(max_length=64)
    package_intact = models.BooleanField(default=True)
    temperature_verified = models.BooleanField(default=True)
    delivered_at = models.DateTimeField()
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="proofs_of_delivery",
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-delivered_at"]
        verbose_name_plural = "Proofs of delivery"

    def __str__(self) -> str:
        return f"POD {self.shipment.shipment_number} ({self.recipient_name})"
