"""URL routing for pharmaceutical products APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    DosageFormViewSet,
    ManufacturerViewSet,
    MedicineCategoryViewSet,
    MedicineViewSet,
)

app_name = "products"

router = DefaultRouter()
router.register("categories", MedicineCategoryViewSet, basename="category")
router.register("manufacturers", ManufacturerViewSet, basename="manufacturer")
router.register("dosage-forms", DosageFormViewSet, basename="dosage-form")
router.register("medicines", MedicineViewSet, basename="medicine")

urlpatterns = [
    path("", include(router.urls)),
]
