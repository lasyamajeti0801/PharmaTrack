"""URL configuration for supplier and procurement APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    PurchaseOrderViewSet,
    PurchaseRequisitionViewSet,
    SupplierMedicineViewSet,
    SupplierViewSet,
)

app_name = "procurement"

router = DefaultRouter()
router.register("suppliers", SupplierViewSet, basename="supplier")
router.register("supplier-offerings", SupplierMedicineViewSet, basename="supplier-offering")
router.register(
    "purchase-requisitions", PurchaseRequisitionViewSet, basename="purchase-requisition"
)
router.register("purchase-orders", PurchaseOrderViewSet, basename="purchase-order")

urlpatterns = [
    path("", include(router.urls)),
]
