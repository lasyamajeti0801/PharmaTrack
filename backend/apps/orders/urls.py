"""URL configuration for customer, order, and distribution APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    DistributorViewSet,
    PharmacyCustomerViewSet,
    SalesOrderViewSet,
    ShipmentViewSet,
)

app_name = "orders"

router = DefaultRouter()
router.register("customers", PharmacyCustomerViewSet, basename="customer")
router.register("sales-orders", SalesOrderViewSet, basename="sales-order")
router.register("shipments", ShipmentViewSet, basename="shipment")
router.register("distributors", DistributorViewSet, basename="distributor")

urlpatterns = [
    path("", include(router.urls)),
]
