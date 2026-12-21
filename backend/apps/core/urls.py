"""Core URL routes."""

from django.urls import path

from .views import APIRootView, GlobalSearchView, HealthCheckView

app_name = "core"

urlpatterns = [
    path("", APIRootView.as_view(), name="api-root"),
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("search/", GlobalSearchView.as_view(), name="global-search"),
]
