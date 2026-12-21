"""URL routing for inventory and warehouse management."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    InventoryItemViewSet,
    StockAdjustmentView,
    StockEntryView,
    StockRemovalView,
    StockTransactionViewSet,
    StockTransferView,
    WarehouseLocationViewSet,
    WarehouseViewSet,
)

app_name = "inventory"

router = DefaultRouter()
router.register("warehouses", WarehouseViewSet, basename="warehouse")
router.register("warehouse-locations", WarehouseLocationViewSet, basename="warehouse-location")
router.register("inventory-transactions", StockTransactionViewSet, basename="stock-transaction")
router.register("inventory", InventoryItemViewSet, basename="inventory-item")

urlpatterns = [
    path("inventory/stock-entry/", StockEntryView.as_view(), name="stock-entry"),
    path("inventory/stock-removal/", StockRemovalView.as_view(), name="stock-removal"),
    path("inventory/transfer/", StockTransferView.as_view(), name="stock-transfer"),
    path("inventory/adjust/", StockAdjustmentView.as_view(), name="stock-adjust"),
    path("", include(router.urls)),
]
