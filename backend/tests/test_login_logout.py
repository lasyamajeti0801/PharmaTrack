"""Tests for secure login and token-revoking logout."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_login_and_logout_blacklists_refresh_token() -> None:
    """Verify /auth/login/ issues tokens and /auth/logout/ revokes refresh token."""
    user = User.objects.create_user(
        email="ops@pharmatrack.io",
        password="StrongPassword123!",
        first_name="Sam",
        last_name="Patel",
        role=RoleChoices.PHARMACIST,
        is_verified=True,
    )
    client = APIClient()

    login_res = client.post(
        reverse("accounts:login"),
        {"email": user.email, "password": "StrongPassword123!"},
        format="json",
    )
    assert login_res.status_code == status.HTTP_200_OK
    access = login_res.json()["access"]
    refresh = login_res.json()["refresh"]

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    logout_res = client.post(
        reverse("accounts:logout"),
        {"refresh": refresh},
        format="json",
    )
    assert logout_res.status_code == status.HTTP_200_OK
    assert logout_res.json()["success"] is True

    # Refresh token must no longer be usable after logout
    refresh_res = client.post(
        reverse("accounts:token-refresh"),
        {"refresh": refresh},
        format="json",
    )
    assert refresh_res.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_logout_requires_authentication() -> None:
    """Verify unauthenticated logout request is denied."""
    client = APIClient()
    res = client.post(reverse("accounts:logout"), {"refresh": "dummy"}, format="json")
    assert res.status_code == status.HTTP_401_UNAUTHORIZED
