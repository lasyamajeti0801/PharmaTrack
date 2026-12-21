"""Tests for pharmaceutical manufacturer management APIs."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_manufacturer_crud_and_filtering() -> None:
    """Verify QC Officer/Pharmacist can manage manufacturers and filter by country."""
    qc = User.objects.create_user(
        email="qc@pharmatrack.io", password="Pw123456!", role=RoleChoices.QC_OFFICER
    )
    auditor = User.objects.create_user(
        email="aud@pharmatrack.io", password="Pw123456!", role=RoleChoices.AUDITOR
    )

    client = APIClient()
    client.force_authenticate(user=qc)

    res = client.post(
        reverse("products:manufacturer-list"),
        {
            "name": "Nordic BioPharma",
            "code": "nbp-01",
            "country": "Denmark",
            "gmp_certificate_number": "EU-GMP-991",
            "contact_email": "qa@nordicbiopharma.example",
        },
        format="json",
    )
    assert res.status_code == status.HTTP_201_CREATED
    assert res.json()["code"] == "NBP-01"

    client.force_authenticate(user=auditor)
    list_res = client.get(reverse("products:manufacturer-list"), {"country": "Denmark"})
    assert list_res.status_code == status.HTTP_200_OK
    assert list_res.json()["count"] == 1

    denied = client.post(
        reverse("products:manufacturer-list"),
        {"name": "Blocked", "code": "BLK", "country": "USA"},
        format="json",
    )
    assert denied.status_code == status.HTTP_403_FORBIDDEN
