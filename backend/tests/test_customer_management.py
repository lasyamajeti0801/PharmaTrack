"""Tests for Task 061 pharmacy customer registration and verification."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_pharmacy_customer_create_verify_and_rbac():
    pharmacist = User.objects.create_user(
        email="pharm061@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )
    distributor = User.objects.create_user(
        email="dist061@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Dist",
        last_name="User",
        role=RoleChoices.DISTRIBUTOR,
        is_active=True,
    )

    client = APIClient()
    client.force_authenticate(user=distributor)
    # Distributor can read customers but cannot register new customer accounts
    assert client.get("/api/v1/customers/").status_code == status.HTTP_200_OK
    forbidden = client.post(
        "/api/v1/customers/",
        {
            "code": "cust-061",
            "name": "Metro Care Pharmacy",
            "pharmacy_license": "pharm-lic-061",
            "email": "orders@metrocare061.test",
        },
        format="json",
    )
    assert forbidden.status_code == status.HTTP_403_FORBIDDEN

    client.force_authenticate(user=pharmacist)
    created = client.post(
        "/api/v1/customers/",
        {
            "code": "cust-061",
            "name": "Metro Care Pharmacy",
            "customer_type": "hospital_pharmacy",
            "pharmacy_license": "pharm-lic-061",
            "email": "orders@metrocare061.test",
            "credit_limit": "50000.00",
        },
        format="json",
    )
    assert created.status_code == status.HTTP_201_CREATED
    assert created.data["code"] == "CUST-061"
    assert created.data["is_verified"] is False
    cust_id = created.data["id"]

    verified = client.post(f"/api/v1/customers/{cust_id}/verify/")
    assert verified.status_code == status.HTTP_200_OK
    assert verified.data["data"]["is_verified"] is True

    deactivated = client.post(f"/api/v1/customers/{cust_id}/deactivate/")
    assert deactivated.status_code == status.HTTP_200_OK
    assert deactivated.data["data"]["is_active"] is False
