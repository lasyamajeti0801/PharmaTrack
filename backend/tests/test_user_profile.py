"""Tests for authenticated user profile management and password rotation."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_profile_get_and_patch_ignores_privileged_fields() -> None:
    """Verify user can update safe profile fields without escalating role."""
    user = User.objects.create_user(
        email="profile@pharmatrack.io",
        password="StrongPassword#2026",
        first_name="Asha",
        last_name="Rao",
        role=RoleChoices.PHARMACIST,
    )
    client = APIClient()
    client.force_authenticate(user=user)

    get_res = client.get(reverse("accounts:user-profile"))
    assert get_res.status_code == status.HTTP_200_OK
    assert get_res.json()["data"]["user"]["email"] == user.email

    patch_res = client.patch(
        reverse("accounts:user-profile"),
        {
            "first_name": "Asha-Updated",
            "phone": "+1-555-0199",
            "department": "Cold Chain Ops",
            "role": RoleChoices.SUPER_ADMIN,
        },
        format="json",
    )
    assert patch_res.status_code == status.HTTP_200_OK
    user.refresh_from_db()
    assert user.first_name == "Asha-Updated"
    assert user.phone == "+1-555-0199"
    assert user.role == RoleChoices.PHARMACIST


@pytest.mark.django_db
def test_change_password_verifies_current_password() -> None:
    """Verify change-password checks old password and persists new password."""
    user = User.objects.create_user(
        email="pwchange@pharmatrack.io",
        password="InitialPassword#2026",
        role=RoleChoices.AUDITOR,
    )
    client = APIClient()
    client.force_authenticate(user=user)

    bad_res = client.post(
        reverse("accounts:change-password"),
        {
            "current_password": "WrongPassword",
            "new_password": "NewPassword#2026",
            "new_password_confirm": "NewPassword#2026",
        },
        format="json",
    )
    assert bad_res.status_code == status.HTTP_400_BAD_REQUEST

    ok_res = client.post(
        reverse("accounts:change-password"),
        {
            "current_password": "InitialPassword#2026",
            "new_password": "NewPassword#2026",
            "new_password_confirm": "NewPassword#2026",
        },
        format="json",
    )
    assert ok_res.status_code == status.HTTP_200_OK
    user.refresh_from_db()
    assert user.check_password("NewPassword#2026")
