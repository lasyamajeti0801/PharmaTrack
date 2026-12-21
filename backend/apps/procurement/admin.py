"""Admin registrations for procurement models."""

from django.contrib import admin

from .models import Supplier, SupplierMedicine


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "license_number",
        "country",
        "reliability_score",
        "is_approved",
        "is_active",
    )
    list_filter = ("is_approved", "is_active", "country")
    search_fields = ("code", "name", "license_number", "email")


@admin.register(SupplierMedicine)
class SupplierMedicineAdmin(admin.ModelAdmin):
    list_display = ("supplier", "medicine", "unit_cost", "minimum_order_quantity", "is_preferred")
    list_filter = ("is_preferred",)
    search_fields = ("supplier__code", "medicine__sku")
