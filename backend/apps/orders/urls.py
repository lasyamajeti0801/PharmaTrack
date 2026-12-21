"""URL configuration for customer, order, and distribution APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import PharmacyCustomerViewSet

app_name = "orders"

router = DefaultRouter()
router.register("customers", PharmacyCustomerViewSet, basename="customer")

urlpatterns = [
    path("", include(router.urls)),
]
