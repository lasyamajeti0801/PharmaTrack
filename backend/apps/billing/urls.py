"""URL configuration for billing and financial APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import InvoiceViewSet, TaxRuleViewSet

app_name = "billing"

router = DefaultRouter()
router.register("invoices", InvoiceViewSet, basename="invoice")
router.register("tax-rules", TaxRuleViewSet, basename="tax-rule")

urlpatterns = [
    path("", include(router.urls)),
]
