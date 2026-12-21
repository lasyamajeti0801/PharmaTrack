"""URL configuration for customer, order, and distribution APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import PharmacyCustomerViewSet, SalesOrderViewSet

app_name = "orders"

router = DefaultRouter()
router.register("customers", PharmacyCustomerViewSet, basename="customer")
router.register("sales-orders", SalesOrderViewSet, basename="sales-order")

urlpatterns = [
    path("", include(router.urls)),
]
