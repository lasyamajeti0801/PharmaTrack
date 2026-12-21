"""URL configuration for customer, order, and distribution APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    DistributorViewSet,
    OrderReturnViewSet,
    PharmacyCustomerViewSet,
    ProofOfDeliveryViewSet,
    SalesOrderViewSet,
    ShipmentViewSet,
)

app_name = "orders"

router = DefaultRouter()
router.register("customers", PharmacyCustomerViewSet, basename="customer")
router.register("sales-orders", SalesOrderViewSet, basename="sales-order")
router.register("shipments", ShipmentViewSet, basename="shipment")
router.register("distributors", DistributorViewSet, basename="distributor")
router.register("returns", OrderReturnViewSet, basename="order-return")
router.register("proof-of-delivery", ProofOfDeliveryViewSet, basename="proof-of-delivery")

urlpatterns = [
    path("", include(router.urls)),
]
