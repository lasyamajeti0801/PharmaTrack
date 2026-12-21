"""Django app configuration for procurement."""

from django.apps import AppConfig


class ProcurementConfig(AppConfig):
    """AppConfig for apps.procurement."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.procurement"
    verbose_name = "Suppliers & Procurement"
