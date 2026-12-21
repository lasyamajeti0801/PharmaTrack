"""URL routes for authentication and user accounts."""

from django.urls import path

from .views import (
    PharmaTrackTokenObtainPairView,
    PharmaTrackTokenRefreshView,
    PharmaTrackTokenVerifyView,
)

app_name = "accounts"

urlpatterns = [
    path("auth/token/", PharmaTrackTokenObtainPairView.as_view(), name="token-obtain-pair"),
    path("auth/token/refresh/", PharmaTrackTokenRefreshView.as_view(), name="token-refresh"),
    path("auth/token/verify/", PharmaTrackTokenVerifyView.as_view(), name="token-verify"),
]
