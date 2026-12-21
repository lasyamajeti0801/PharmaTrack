"""Tests for Super Admin user administration endpoints."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_admin_can_create_filter_and_toggle_users() -> None:
    """Verify Super Admin can manage users and cannot self-deactivate."""
    admin = User.objects.create_superuser(
        email="super@pharmatrack.io",
        password="AdminPassword#2026",
        first_name="Root",
        last_name="Admin",
    )
    client = APIClient()
    client.force_authenticate(user=admin)

    create_res = client.post(
        reverse("accounts:admin-users-list"),
        {
            "email": "dist.user@pharmatrack.io",
            "password": "DistPassword#2026",
            "first_name": "Alex",
            "last_name": "Morgan",
            "role": RoleChoices.DISTRIBUTOR,
            "is_active": True,
            "is_verified": True,
        },
        format="json",
    )
    assert create_res.status_code == status.HTTP_201_CREATED
    created_id = create_res.json()["id"]

    list_res = client.get(
        reverse("accounts:admin-users-list"),
        {"role": RoleChoices.DISTRIBUTOR},
    )
    assert list_res.status_code == status.HTTP_200_OK
    assert list_res.json()["count"] == 1

    toggle_res = client.post(
        reverse("accounts:admin-users-toggle-active", args=[created_id]),
    )
    assert toggle_res.status_code == status.HTTP_200_OK
    assert toggle_res.json()["data"]["is_active"] is False

    self_toggle = client.post(
        reverse("accounts:admin-users-toggle-active", args=[admin.id]),
    )
    assert self_toggle.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_non_admin_forbidden_from_user_management() -> None:
    """Verify non-admin roles receive 403 Forbidden on /api/v1/users/."""
    pharmacist = User.objects.create_user(
        email="pharm@pharmatrack.io",
        password="PharmPassword#2026",
        role=RoleChoices.PHARMACIST,
    )
    client = APIClient()
    client.force_authenticate(user=pharmacist)

    res = client.get(reverse("accounts:admin-users-list"))
    assert res.status_code == status.HTTP_403_FORBIDDEN
