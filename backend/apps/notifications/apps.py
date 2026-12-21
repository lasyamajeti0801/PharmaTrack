"""AppConfig for notifications."""

from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    """Configuration for centralized alerts and notifications."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.notifications"
    verbose_name = "Notifications"
