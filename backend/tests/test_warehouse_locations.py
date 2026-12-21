"""Tests for warehouse location management and cold-chain compatibility validation."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import Warehouse
from apps.products.models import StorageCondition

User = get_user_model()


@pytest.mark.django_db
def test_warehouse_location_crud_and_cold_chain_check() -> None:
    """Verify cold-chain locations cannot be added to non-cold-chain warehouses."""
    wh_mgr = User.objects.create_user(
        email="wh@pharmatrack.io", password="Pw123456!", role=RoleChoices.WAREHOUSE_MANAGER
    )
    ambient_wh = Warehouse.objects.create(
        code="WH-AMB",
        name="Ambient Only Depot",
        address="10 Dry St",
        city="Dallas",
        country="USA",
        supports_cold_chain=False,
    )
    cold_wh = Warehouse.objects.create(
        code="WH-CLD",
        name="Cold Hub",
        address="20 Ice Rd",
        city="Denver",
        country="USA",
        supports_cold_chain=True,
    )

    client = APIClient()
    client.force_authenticate(user=wh_mgr)
    url = reverse("inventory:warehouse-location-list")

    bad_res = client.post(
        url,
        {
            "warehouse": str(ambient_wh.id),
            "code": "CR-01",
            "zone_name": "Cold Room 1",
            "storage_condition": StorageCondition.REFRIGERATED,
        },
        format="json",
    )
    assert bad_res.status_code == status.HTTP_400_BAD_REQUEST

    ok_res = client.post(
        url,
        {
            "warehouse": str(cold_wh.id),
            "code": "cr-01",
            "zone_name": "Cold Room 1",
            "storage_condition": StorageCondition.REFRIGERATED,
            "is_quarantine_zone": False,
        },
        format="json",
    )
    assert ok_res.status_code == status.HTTP_201_CREATED
    assert ok_res.json()["code"] == "CR-01"
