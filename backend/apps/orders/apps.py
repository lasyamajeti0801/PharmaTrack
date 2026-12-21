"""Django app configuration for orders and distribution."""

from django.apps import AppConfig


class OrdersConfig(AppConfig):
    """AppConfig for apps.orders."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.orders"
    verbose_name = "Orders & Distribution"
