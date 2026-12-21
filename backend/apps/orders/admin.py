"""Admin registrations for orders and distribution models."""

from django.contrib import admin

from .models import PharmacyCustomer


@admin.register(PharmacyCustomer)
class PharmacyCustomerAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "customer_type",
        "pharmacy_license",
        "credit_limit",
        "is_verified",
        "is_active",
    )
    list_filter = ("customer_type", "is_verified", "is_active")
    search_fields = ("code", "name", "pharmacy_license", "email")
