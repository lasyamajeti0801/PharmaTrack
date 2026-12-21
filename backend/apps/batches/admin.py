"""Admin registrations for batch models."""

from django.contrib import admin

from .models import DamagedStockReport, ExpiryAlertConfig, MedicineBatch, MedicineRecall


@admin.register(ExpiryAlertConfig)
class ExpiryAlertConfigAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "critical_days", "warning_days", "notify_role", "is_active")
    list_filter = ("is_active", "notify_role")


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


@admin.register(MedicineRecall)
class MedicineRecallAdmin(admin.ModelAdmin):
    list_display = ("recall_number", "medicine", "severity", "status", "initiated_at")
    list_filter = ("severity", "status")
    search_fields = ("recall_number", "medicine__sku", "medicine__brand_name")


@admin.register(DamagedStockReport)
class DamagedStockReportAdmin(admin.ModelAdmin):
    list_display = (
        "report_number",
        "batch",
        "warehouse",
        "quantity_damaged",
        "cause",
        "disposal_status",
    )
    list_filter = ("cause", "disposal_status", "warehouse")
    search_fields = ("report_number", "batch__batch_number")
