"""URL configuration for billing and financial APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    DiscountRuleViewSet,
    InvoiceViewSet,
    PaymentTransactionViewSet,
    SupplierPayableViewSet,
    TaxRuleViewSet,
)

app_name = "billing"

router = DefaultRouter()
router.register("invoices", InvoiceViewSet, basename="invoice")
router.register("tax-rules", TaxRuleViewSet, basename="tax-rule")
router.register("discounts", DiscountRuleViewSet, basename="discount")
router.register("payments", PaymentTransactionViewSet, basename="payment")
router.register("payables", SupplierPayableViewSet, basename="payable")

urlpatterns = [
    path("", include(router.urls)),
]
