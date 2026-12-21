"""Admin registrations for notifications."""

from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "severity", "target_role", "is_read", "created_at")
    list_filter = ("category", "severity", "is_read")
    search_fields = ("title", "message", "reference_key")
