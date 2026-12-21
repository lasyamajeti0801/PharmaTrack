"""AppConfig for batches."""

from django.apps import AppConfig


class BatchesConfig(AppConfig):
    """Configuration for batch tracking and expiry management."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.batches"
    verbose_name = "Batches & Expiry"
