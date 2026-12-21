"""URL routing for inventory and warehouse management."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import WarehouseLocationViewSet, WarehouseViewSet

app_name = "inventory"

router = DefaultRouter()
router.register("warehouses", WarehouseViewSet, basename="warehouse")
router.register("warehouse-locations", WarehouseLocationViewSet, basename="warehouse-location")

urlpatterns = [
    path("", include(router.urls)),
]
