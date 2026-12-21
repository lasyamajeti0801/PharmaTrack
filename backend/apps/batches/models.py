"""Normalized relational models for medicine batch traceability."""

from __future__ import annotations

from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.accounts.models import RoleChoices
from apps.core.models import UUIDTimeStampedModel
from apps.inventory.models import Warehouse, WarehouseLocation
from apps.products.models import Medicine, MedicineCategory


class BatchStatus(models.TextChoices):
    """Lifecycle status of a pharmaceutical production batch."""

    ACTIVE = "active", "Active"
    QUARANTINED = "quarantined", "Quarantined"
    EXPIRED = "expired", "Expired"
    RECALLED = "recalled", "Recalled"
    DEPLETED = "depleted", "Depleted"


class MedicineBatch(UUIDTimeStampedModel):
    """Individual traceable lot/batch of a pharmaceutical medicine."""

    batch_number = models.CharField(max_length=80, unique=True, db_index=True)
    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.PROTECT,
        related_name="batches",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="batches",
    )
    location = models.ForeignKey(
        WarehouseLocation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="batches",
    )
    manufacturing_date = models.DateField(db_index=True)
    expiry_date = models.DateField(db_index=True)
    initial_quantity = models.PositiveIntegerField()
    quantity_remaining = models.PositiveIntegerField()
    status = models.CharField(
        max_length=24,
        choices=BatchStatus.choices,
        default=BatchStatus.ACTIVE,
        db_index=True,
    )
    certificate_of_analysis = models.CharField(max_length=128, blank=True)
    quarantine_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["expiry_date", "created_at"]
        verbose_name_plural = "Medicine batches"
        constraints = [
            models.CheckConstraint(
                condition=Q(expiry_date__gt=F("manufacturing_date")),
                name="chk_batch_expiry_after_mfg",
            ),
            models.CheckConstraint(
                condition=Q(quantity_remaining__lte=F("initial_quantity")),
                name="chk_batch_remaining_lte_initial",
            ),
        ]
        indexes = [
            models.Index(fields=["medicine", "warehouse", "status", "expiry_date"]),
        ]

    @property
    def shelf_life_days(self) -> int:
        """Total shelf life in days between manufacturing and expiry."""
        return max(1, (self.expiry_date - self.manufacturing_date).days)

    @property
    def remaining_shelf_life_pct(self) -> float:
        """Remaining shelf life percentage relative to total shelf life."""
        remaining = max(0, (self.expiry_date - date.today()).days)
        return round(min(100.0, (remaining / self.shelf_life_days) * 100.0), 2)

    @property
    def is_expired(self) -> bool:
        """Return True if the batch expiry date is today or earlier."""
        return self.expiry_date <= date.today()

    @property
    def is_allocatable(self) -> bool:
        """Return True if batch is active, non-expired, and has remaining units."""
        return (
            self.status == BatchStatus.ACTIVE
            and not self.is_expired
            and self.quantity_remaining > 0
        )

    def clean(self) -> None:
        if self.manufacturing_date > date.today():
            raise ValidationError(
                {"manufacturing_date": "Manufacturing date cannot be in the future."}
            )
        if self.expiry_date <= self.manufacturing_date:
            raise ValidationError({"expiry_date": "Expiry date must be after manufacturing date."})
        if self.quantity_remaining > self.initial_quantity:
            raise ValidationError(
                {"quantity_remaining": "Remaining quantity cannot exceed initial quantity."}
            )

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.batch_number} ({self.medicine.sku}, exp {self.expiry_date})"


class ExpiryAlertConfig(UUIDTimeStampedModel):
    """Configurable lead-time thresholds for automated expiry notifications."""

    name = models.CharField(max_length=120, unique=True)
    category = models.OneToOneField(
        MedicineCategory,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="expiry_alert_config",
    )
    warning_days = models.PositiveIntegerField(default=60)
    critical_days = models.PositiveIntegerField(default=15)
    notify_role = models.CharField(
        max_length=32,
        choices=RoleChoices.choices,
        default=RoleChoices.PHARMACIST,
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def clean(self) -> None:
        if self.critical_days > self.warning_days:
            raise ValidationError(
                {"critical_days": "Critical days threshold cannot exceed warning days."}
            )

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        scope = self.category.code if self.category else "GLOBAL"
        return f"{self.name} [{scope}: {self.critical_days}/{self.warning_days}d]"


class RecallSeverity(models.TextChoices):
    """Regulatory severity classification for medicine recalls."""

    CLASS_I = "class_i", "Class I - Critical Hazard"
    CLASS_II = "class_ii", "Class II - Reversible Hazard"
    CLASS_III = "class_iii", "Class III - Minor Defect"


class RecallStatus(models.TextChoices):
    """Lifecycle states of a product recall workflow."""

    INITIATED = "initiated", "Initiated"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class MedicineRecall(UUIDTimeStampedModel):
    """Track safety/regulatory recalls across medicine batches and warehouses."""

    recall_number = models.CharField(max_length=64, unique=True, db_index=True)
    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.PROTECT,
        related_name="recalls",
    )
    batches = models.ManyToManyField(
        MedicineBatch,
        blank=True,
        related_name="recalls",
    )
    severity = models.CharField(
        max_length=16,
        choices=RecallSeverity.choices,
        default=RecallSeverity.CLASS_I,
    )
    status = models.CharField(
        max_length=24,
        choices=RecallStatus.choices,
        default=RecallStatus.INITIATED,
        db_index=True,
    )
    reason = models.TextField()
    regulatory_authority = models.CharField(max_length=120, blank=True)
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="initiated_recalls",
    )
    initiated_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-initiated_at"]

    def __str__(self) -> str:
        return f"{self.recall_number} ({self.medicine.sku}, {self.severity})"


class DamageCause(models.TextChoices):
    """Categorized root causes for damaged pharmaceutical stock."""

    PHYSICAL_BREAKAGE = "physical_breakage", "Physical Breakage"
    MOISTURE_EXPOSURE = "moisture_exposure", "Moisture Exposure"
    TEMPERATURE_EXCURSION = "temperature_excursion", "Temperature Excursion"
    PACKAGING_DEFECT = "packaging_defect", "Packaging Defect"
    CONTAMINATION = "contamination", "Contamination"
    OTHER = "other", "Other"


class DamageDisposalStatus(models.TextChoices):
    """Disposition tracking status for damaged stock."""

    REPORTED = "reported", "Reported"
    INSPECTED = "inspected", "Inspected"
    DISPOSED = "disposed", "Disposed"


class DamagedStockReport(UUIDTimeStampedModel):
    """Track damaged batch units deducted from inventory through disposal."""

    report_number = models.CharField(max_length=64, unique=True, db_index=True)
    batch = models.ForeignKey(
        MedicineBatch,
        on_delete=models.PROTECT,
        related_name="damage_reports",
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.PROTECT,
        related_name="damage_reports",
    )
    quantity_damaged = models.PositiveIntegerField()
    cause = models.CharField(
        max_length=32,
        choices=DamageCause.choices,
        default=DamageCause.PHYSICAL_BREAKAGE,
    )
    disposal_status = models.CharField(
        max_length=24,
        choices=DamageDisposalStatus.choices,
        default=DamageDisposalStatus.REPORTED,
    )
    notes = models.TextField(blank=True)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="damage_reports",
    )
    disposed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.report_number} ({self.batch.batch_number}: {self.quantity_damaged})"
