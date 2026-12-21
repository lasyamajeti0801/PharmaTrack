"""URL routing for inventory and warehouse management."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import WarehouseViewSet

app_name = "inventory"

router = DefaultRouter()
router.register("warehouses", WarehouseViewSet, basename="warehouse")

urlpatterns = [
    path("", include(router.urls)),
]
