"""AppConfig for products."""

from django.apps import AppConfig


class ProductsConfig(AppConfig):
    """Configuration for the pharmaceutical products application."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.products"
    verbose_name = "Pharmaceutical Products"
