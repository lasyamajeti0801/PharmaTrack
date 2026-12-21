"""Normalized relational models for medicine batch traceability."""

from __future__ import annotations

from datetime import date

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.core.models import UUIDTimeStampedModel
from apps.inventory.models import Warehouse, WarehouseLocation
from apps.products.models import Medicine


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
