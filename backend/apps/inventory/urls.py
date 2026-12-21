"""URL routing for inventory and warehouse management."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    InventoryItemViewSet,
    StockEntryView,
    WarehouseLocationViewSet,
    WarehouseViewSet,
)

app_name = "inventory"

router = DefaultRouter()
router.register("warehouses", WarehouseViewSet, basename="warehouse")
router.register("warehouse-locations", WarehouseLocationViewSet, basename="warehouse-location")
router.register("inventory", InventoryItemViewSet, basename="inventory-item")

urlpatterns = [
    path("inventory/stock-entry/", StockEntryView.as_view(), name="stock-entry"),
    path("", include(router.urls)),
]
