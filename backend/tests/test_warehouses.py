"""Tests for warehouse registration and RBAC enforcement."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_warehouse_registration_and_rbac() -> None:
    """Verify Warehouse Manager can register warehouses while Pharmacist is read-only."""
    wh_mgr = User.objects.create_user(
        email="wh@pharmatrack.io", password="Pw123456!", role=RoleChoices.WAREHOUSE_MANAGER
    )
    pharmacist = User.objects.create_user(
        email="pharm@pharmatrack.io", password="Pw123456!", role=RoleChoices.PHARMACIST
    )

    client = APIClient()
    client.force_authenticate(user=wh_mgr)

    res = client.post(
        reverse("inventory:warehouse-list"),
        {
            "code": "wh-cold-01",
            "name": "Cold Chain Central",
            "address": "400 Logistics Blvd",
            "city": "Chicago",
            "country": "USA",
            "supports_cold_chain": True,
            "capacity_units": 50000,
        },
        format="json",
    )
    assert res.status_code == status.HTTP_201_CREATED
    assert res.json()["code"] == "WH-COLD-01"

    client.force_authenticate(user=pharmacist)
    list_res = client.get(reverse("inventory:warehouse-list"))
    assert list_res.status_code == status.HTTP_200_OK
    assert list_res.json()["count"] == 1

    denied = client.post(
        reverse("inventory:warehouse-list"),
        {"code": "WH-2", "name": "Blocked", "address": "X", "city": "Y", "country": "USA"},
        format="json",
    )
    assert denied.status_code == status.HTTP_403_FORBIDDEN
