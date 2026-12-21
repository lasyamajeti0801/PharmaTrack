"""Tests for API rate limiting, XSS input validation, and security headers."""

import pytest
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.core.validators import validate_clean_code, validate_no_html_tags


def test_security_validators_reject_xss_and_invalid_codes() -> None:
    """Verify HTML/script tags and malformed identifier codes raise ValidationError."""
    assert validate_no_html_tags("Central Warehouse A") == "Central Warehouse A"

    with pytest.raises(ValidationError):
        validate_no_html_tags("<script>alert(1)</script>")

    with pytest.raises(ValidationError):
        validate_no_html_tags("javascript:alert(1)")

    assert validate_clean_code("WH-NORTH-01") == "WH-NORTH-01"
    with pytest.raises(ValidationError):
        validate_clean_code("bad code!")


@pytest.mark.django_db
def test_auth_endpoint_rate_limiting_and_security_headers() -> None:
    """Verify AuthEndpointThrottle returns 429 after limit and headers are set."""
    cache.clear()
    client = APIClient()

    with override_settings(
        REST_FRAMEWORK={
            "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
            "DEFAULT_AUTHENTICATION_CLASSES": (
                "rest_framework_simplejwt.authentication.JWTAuthentication",
            ),
            "DEFAULT_THROTTLE_CLASSES": ("rest_framework.throttling.AnonRateThrottle",),
            "DEFAULT_THROTTLE_RATES": {
                "anon": "100/minute",
                "user": "100/minute",
                "auth": "2/minute",
            },
            "EXCEPTION_HANDLER": "apps.core.exceptions.pharmatrack_exception_handler",
        }
    ):
        url = reverse("accounts:login")
        r1 = client.post(url, {"email": "x@y.com", "password": "bad"}, format="json")
        r2 = client.post(url, {"email": "x@y.com", "password": "bad"}, format="json")
        r3 = client.post(url, {"email": "x@y.com", "password": "bad"}, format="json")

    assert r1.status_code == status.HTTP_401_UNAUTHORIZED
    assert r2.status_code == status.HTTP_401_UNAUTHORIZED
    assert r3.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    assert r3["X-Content-Type-Options"] == "nosniff"
    assert r3["Cache-Control"] == "no-store"
    cache.clear()
