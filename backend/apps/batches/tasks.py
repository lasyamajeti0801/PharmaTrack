"""Celery background tasks for scheduled expiry monitoring."""

from celery import shared_task

from .services import scan_and_notify_expiring_batches


@shared_task(name="batches.scan_expiry_notifications")
def run_expiry_notification_scan() -> dict[str, int]:
    """Run periodic scan for expiring medicine batches."""
    return scan_and_notify_expiring_batches()
