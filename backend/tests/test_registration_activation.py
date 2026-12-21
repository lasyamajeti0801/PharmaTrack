"""Tests for user registration and cryptographic account activation."""

import re

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_register_and_activate_account_flow() -> None:
    """Verify registration creates inactive user, sends email, and activates via token."""
    client = APIClient()
    register_url = reverse("accounts:register")

    res = client.post(
        register_url,
        {
            "email": "new.pharmacist@pharmatrack.io",
            "password": "ComplexPassword#2026",
            "password_confirm": "ComplexPassword#2026",
            "first_name": "Elena",
            "last_name": "Vance",
            "role": RoleChoices.PHARMACIST,
            "department": "Dispensary",
        },
        format="json",
    )
    assert res.status_code == status.HTTP_201_CREATED
    user = User.objects.get(email="new.pharmacist@pharmatrack.io")
    assert user.is_active is False
    assert user.is_verified is False

    # Cannot log in before activation
    login_res = client.post(
        reverse("accounts:token-obtain-pair"),
        {"email": user.email, "password": "ComplexPassword#2026"},
        format="json",
    )
    assert login_res.status_code == status.HTTP_401_UNAUTHORIZED

    assert len(mail.outbox) == 1
    body = mail.outbox[0].body
    match = re.search(r"uid=([^\s]+)\s+and\s+token=([^\s.]+)", body)
    assert match is not None
    uid, token = match.group(1), match.group(2)

    activate_res = client.post(
        reverse("accounts:activate"),
        {"uid": uid, "token": token},
        format="json",
    )
    assert activate_res.status_code == status.HTTP_200_OK

    user.refresh_from_db()
    assert user.is_active is True
    assert user.is_verified is True

    # Login succeeds after activation
    login_after = client.post(
        reverse("accounts:token-obtain-pair"),
        {"email": user.email, "password": "ComplexPassword#2026"},
        format="json",
    )
    assert login_after.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_register_blocks_super_admin_self_assignment() -> None:
    """Verify users cannot self-register with super_admin role."""
    client = APIClient()
    res = client.post(
        reverse("accounts:register"),
        {
            "email": "attacker@pharmatrack.io",
            "password": "ComplexPassword#2026",
            "password_confirm": "ComplexPassword#2026",
            "first_name": "Bad",
            "last_name": "Actor",
            "role": RoleChoices.SUPER_ADMIN,
        },
        format="json",
    )
    assert res.status_code == status.HTTP_400_BAD_REQUEST
    assert not User.objects.filter(email="attacker@pharmatrack.io").exists()


@pytest.mark.django_db
def test_activate_rejects_invalid_token() -> None:
    """Verify invalid activation tokens are rejected."""
    client = APIClient()
    res = client.post(
        reverse("accounts:activate"),
        {"uid": "invalid", "token": "bad-token"},
        format="json",
    )
    assert res.status_code == status.HTTP_400_BAD_REQUEST
