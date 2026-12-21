"""Django admin registrations for pharmaceutical product models."""

from django.contrib import admin

from .models import DosageForm, Manufacturer, Medicine, MedicineCategory


@admin.register(MedicineCategory)
class MedicineCategoryAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("code", "name")


@admin.register(Manufacturer)
class ManufacturerAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "country", "gmp_certificate_number", "is_active")
    list_filter = ("country", "is_active")
    search_fields = ("code", "name", "gmp_certificate_number")


@admin.register(DosageForm)
class DosageFormAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "route_of_administration", "unit_of_measure")
    search_fields = ("code", "name", "route_of_administration")


@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    list_display = (
        "sku",
        "brand_name",
        "generic_name",
        "strength",
        "category",
        "storage_condition",
        "cold_chain_required",
        "unit_price",
        "is_active",
    )
    list_filter = ("category", "storage_condition", "cold_chain_required", "is_active")
    search_fields = ("sku", "brand_name", "generic_name", "barcode", "ndc_code")
