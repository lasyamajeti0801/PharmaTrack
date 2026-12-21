"""Tests for medicine category management CRUD and RBAC permissions."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_category_crud_and_rbac_permissions() -> None:
    """Verify Pharmacist can manage categories while Auditor is read-only."""
    pharmacist = User.objects.create_user(
        email="pharm@pharmatrack.io", password="Pw123456!", role=RoleChoices.PHARMACIST
    )
    auditor = User.objects.create_user(
        email="aud@pharmatrack.io", password="Pw123456!", role=RoleChoices.AUDITOR
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)

    create_res = client.post(
        reverse("products:category-list"),
        {"name": "Antibiotics", "code": "abx", "description": "Bacterial infections"},
        format="json",
    )
    assert create_res.status_code == status.HTTP_201_CREATED
    assert create_res.json()["code"] == "ABX"
    cat_id = create_res.json()["id"]

    # Auditor can read but cannot mutate
    client.force_authenticate(user=auditor)
    list_res = client.get(reverse("products:category-list"))
    assert list_res.status_code == status.HTTP_200_OK
    assert list_res.json()["count"] == 1

    blocked = client.post(
        reverse("products:category-list"),
        {"name": "Vaccines", "code": "VAC"},
        format="json",
    )
    assert blocked.status_code == status.HTTP_403_FORBIDDEN

    # Pharmacist can update and delete unused category
    client.force_authenticate(user=pharmacist)
    patch_res = client.patch(
        reverse("products:category-detail", args=[cat_id]),
        {"is_active": False},
        format="json",
    )
    assert patch_res.status_code == status.HTTP_200_OK
    assert patch_res.json()["is_active"] is False

    del_res = client.delete(reverse("products:category-detail", args=[cat_id]))
    assert del_res.status_code == status.HTTP_204_NO_CONTENT
