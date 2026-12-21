"""URL routing for pharmaceutical products APIs."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import MedicineCategoryViewSet

app_name = "products"

router = DefaultRouter()
router.register("categories", MedicineCategoryViewSet, basename="category")

urlpatterns = [
    path("", include(router.urls)),
]
