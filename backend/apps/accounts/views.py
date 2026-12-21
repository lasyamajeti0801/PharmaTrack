"""JWT authentication views for PharmaTrack."""

from drf_spectacular.utils import extend_schema
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

from .serializers import PharmaTrackTokenObtainPairSerializer


@extend_schema(tags=["Authentication"])
class PharmaTrackTokenObtainPairView(TokenObtainPairView):
    """Obtain JWT access and refresh token pair."""

    serializer_class = PharmaTrackTokenObtainPairSerializer


@extend_schema(tags=["Authentication"])
class PharmaTrackTokenRefreshView(TokenRefreshView):
    """Rotate refresh token and issue a fresh access token."""


@extend_schema(tags=["Authentication"])
class PharmaTrackTokenVerifyView(TokenVerifyView):
    """Verify validity of an issued JWT token."""
