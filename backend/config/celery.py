"""Celery application configuration for PharmaTrack."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("pharmatrack")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
