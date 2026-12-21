"""Django app configuration for AI analytics."""

from django.apps import AppConfig


class AnalyticsConfig(AppConfig):
    """AppConfig for apps.analytics."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.analytics"
    verbose_name = "AI & Intelligent Analytics"
