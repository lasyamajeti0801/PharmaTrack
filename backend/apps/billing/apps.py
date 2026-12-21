"""Django app configuration for billing and financials."""

from django.apps import AppConfig


class BillingConfig(AppConfig):
    """AppConfig for apps.billing."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.billing"
    verbose_name = "Billing & Financials"
