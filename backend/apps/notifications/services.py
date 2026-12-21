"""Helper services for issuing deduplicated supply chain notifications."""

from __future__ import annotations

from typing import Any

from .models import Notification, NotificationCategory, NotificationSeverity


def emit_notification(
    *,
    title: str,
    message: str,
    category: str = NotificationCategory.SYSTEM,
    severity: str = NotificationSeverity.INFO,
    target_role: str = "",
    reference_key: str = "",
    metadata: dict[str, Any] | None = None,
    deduplicate_unread: bool = True,
) -> Notification:
    """Create a notification, optionally avoiding duplicate unread alerts for same key."""
    if deduplicate_unread and reference_key:
        existing = Notification.objects.filter(
            reference_key=reference_key, is_read=False
        ).first()
        if existing is not None:
            return existing

    return Notification.objects.create(
        title=title,
        message=message,
        category=category,
        severity=severity,
        target_role=target_role,
        reference_key=reference_key,
        metadata=metadata or {},
    )
