"""URL configuration for supplier and procurement APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import SupplierMedicineViewSet, SupplierViewSet

app_name = "procurement"

router = DefaultRouter()
router.register("suppliers", SupplierViewSet, basename="supplier")
router.register("supplier-offerings", SupplierMedicineViewSet, basename="supplier-offering")

urlpatterns = [
    path("", include(router.urls)),
]
