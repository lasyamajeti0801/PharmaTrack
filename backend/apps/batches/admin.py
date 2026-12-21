"""Admin registrations for batch models."""

from django.contrib import admin

from .models import MedicineBatch


@admin.register(MedicineBatch)
class MedicineBatchAdmin(admin.ModelAdmin):
    list_display = (
        "batch_number",
        "medicine",
        "warehouse",
        "manufacturing_date",
        "expiry_date",
        "quantity_remaining",
        "status",
    )
    list_filter = ("status", "warehouse", "expiry_date")
    search_fields = ("batch_number", "medicine__sku", "medicine__brand_name")
