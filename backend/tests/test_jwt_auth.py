"""Tests for JWT authentication, claims, rotation, and verification."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_jwt_obtain_verify_and_rotate() -> None:
    """Verify JWT token issuance, custom claims, verification, and refresh rotation."""
    user = User.objects.create_user(
        email="jwt.user@pharmatrack.io",
        password="StrongPassword123!",
        first_name="Maya",
        last_name="Lin",
        role=RoleChoices.WAREHOUSE_MANAGER,
        is_verified=True,
    )
    client = APIClient()

    obtain_res = client.post(
        reverse("accounts:token-obtain-pair"),
        {"email": user.email, "password": "StrongPassword123!"},
        format="json",
    )
    assert obtain_res.status_code == status.HTTP_200_OK
    payload = obtain_res.json()
    assert "access" in payload
    assert "refresh" in payload
    assert payload["user"]["role"] == RoleChoices.WAREHOUSE_MANAGER

    decoded = AccessToken(payload["access"])
    assert decoded["role"] == RoleChoices.WAREHOUSE_MANAGER
    assert decoded["email"] == user.email

    verify_res = client.post(
        reverse("accounts:token-verify"),
        {"token": payload["access"]},
        format="json",
    )
    assert verify_res.status_code == status.HTTP_200_OK

    refresh_res = client.post(
        reverse("accounts:token-refresh"),
        {"refresh": payload["refresh"]},
        format="json",
    )
    assert refresh_res.status_code == status.HTTP_200_OK
    assert "access" in refresh_res.json()

    # Reusing the rotated refresh token must fail due to blacklisting
    reused_res = client.post(
        reverse("accounts:token-refresh"),
        {"refresh": payload["refresh"]},
        format="json",
    )
    assert reused_res.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_jwt_rejects_inactive_user() -> None:
    """Verify inactive users cannot obtain JWT tokens."""
    User.objects.create_user(
        email="inactive@pharmatrack.io",
        password="StrongPassword123!",
        is_active=False,
    )
    client = APIClient()
    res = client.post(
        reverse("accounts:token-obtain-pair"),
        {"email": "inactive@pharmatrack.io", "password": "StrongPassword123!"},
        format="json",
    )
    assert res.status_code == status.HTTP_401_UNAUTHORIZED
