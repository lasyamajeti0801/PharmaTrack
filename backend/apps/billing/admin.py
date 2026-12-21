"""Admin registrations for billing and financial models."""

from django.contrib import admin

from .models import DiscountRule, Invoice, InvoiceItem, PaymentTransaction, TaxRule


@admin.register(TaxRule)
class TaxRuleAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "rate_percentage", "region", "is_active")
    list_filter = ("is_active", "region")
    search_fields = ("code", "name")


@admin.register(DiscountRule)
class DiscountRuleAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "discount_type", "value", "minimum_order_amount", "is_active")
    list_filter = ("discount_type", "is_active")
    search_fields = ("code", "name")


class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = (
        "invoice_number",
        "customer",
        "status",
        "total_amount",
        "amount_paid",
        "due_date",
    )
    list_filter = ("status", "due_date", "currency")
    search_fields = ("invoice_number", "customer__code", "customer__name")
    inlines = [InvoiceItemInline]


@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):
    list_display = (
        "transaction_reference",
        "invoice",
        "customer",
        "amount",
        "payment_method",
        "status",
        "paid_at",
    )
    list_filter = ("status", "payment_method", "paid_at")
    search_fields = ("transaction_reference", "invoice__invoice_number", "customer__code")
