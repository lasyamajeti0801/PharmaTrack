"""URL configuration for supplier and procurement APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

app_name = "procurement"

router = DefaultRouter()

urlpatterns = [
    path("", include(router.urls)),
]
