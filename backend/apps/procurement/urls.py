"""URL configuration for supplier and procurement APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    GoodsReceiptViewSet,
    PurchaseOrderViewSet,
    PurchaseRequisitionViewSet,
    SupplierMedicineViewSet,
    SupplierPaymentViewSet,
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
router.register("goods-receipts", GoodsReceiptViewSet, basename="goods-receipt")
router.register("supplier-payments", SupplierPaymentViewSet, basename="supplier-payment")

urlpatterns = [
    path("", include(router.urls)),
]
