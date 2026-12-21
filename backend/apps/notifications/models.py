"""Notification model for low-stock, expiry, cold-chain, and operational alerts."""

from __future__ import annotations

from django.conf import settings
from django.db import models

from apps.core.models import UUIDTimeStampedModel


class NotificationSeverity(models.TextChoices):
    """Alert severity classifications."""

    INFO = "info", "Info"
    WARNING = "warning", "Warning"
    CRITICAL = "critical", "Critical"


class NotificationCategory(models.TextChoices):
    """Supply chain alert domain categories."""

    LOW_STOCK = "low_stock", "Low Stock"
    EXPIRY = "expiry", "Expiry Alert"
    COLD_CHAIN = "cold_chain", "Cold Chain Alert"
    RECALL = "recall", "Medicine Recall"
    ORDER = "order", "Order & Shipment"
    SYSTEM = "system", "System"


class Notification(UUIDTimeStampedModel):
    """Operational notification record visible to targeted roles or users."""

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    target_role = models.CharField(max_length=32, blank=True, db_index=True)
    category = models.CharField(
        max_length=32,
        choices=NotificationCategory.choices,
        default=NotificationCategory.SYSTEM,
        db_index=True,
    )
    severity = models.CharField(
        max_length=16,
        choices=NotificationSeverity.choices,
        default=NotificationSeverity.INFO,
        db_index=True,
    )
    title = models.CharField(max_length=180)
    message = models.TextField()
    reference_key = models.CharField(max_length=128, blank=True, db_index=True)
    is_read = models.BooleanField(default=False, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["category", "is_read", "created_at"]),
            models.Index(fields=["target_role", "is_read", "created_at"]),
            models.Index(fields=["recipient", "is_read", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"[{self.severity.upper()}] {self.title}"
