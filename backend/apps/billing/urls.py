"""URL configuration for billing and financial APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import InvoiceViewSet

app_name = "billing"

router = DefaultRouter()
router.register("invoices", InvoiceViewSet, basename="invoice")

urlpatterns = [
    path("", include(router.urls)),
]
