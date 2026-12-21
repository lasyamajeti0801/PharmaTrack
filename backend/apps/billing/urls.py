"""URL configuration for billing and financial APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

app_name = "billing"

router = DefaultRouter()

urlpatterns = [
    path("", include(router.urls)),
]
