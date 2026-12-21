"""URL routing for batch and expiry endpoints."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    DamagedStockReportViewSet,
    ExpiryAlertConfigViewSet,
    MedicineBatchViewSet,
    MedicineRecallViewSet,
)

app_name = "batches"

router = DefaultRouter()
router.register("expiry-alert-configs", ExpiryAlertConfigViewSet, basename="expiry-alert-config")
router.register("recalls", MedicineRecallViewSet, basename="recall")
router.register("damaged-stock", DamagedStockReportViewSet, basename="damaged-stock")
router.register("batches", MedicineBatchViewSet, basename="batch")

urlpatterns = [
    path("", include(router.urls)),
]
