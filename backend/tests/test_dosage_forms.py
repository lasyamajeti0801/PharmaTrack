"""Tests for pharmaceutical dosage form management APIs."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_dosage_form_crud_and_filtering() -> None:
    """Verify Pharmacist can manage dosage forms and filter by route."""
    pharmacist = User.objects.create_user(
        email="pharm@pharmatrack.io", password="Pw123456!", role=RoleChoices.PHARMACIST
    )
    client = APIClient()
    client.force_authenticate(user=pharmacist)

    create_res = client.post(
        reverse("products:dosage-form-list"),
        {
            "name": "Oral Suspension",
            "code": "susp",
            "route_of_administration": "Oral",
            "unit_of_measure": "bottle",
        },
        format="json",
    )
    assert create_res.status_code == status.HTTP_201_CREATED
    assert create_res.json()["code"] == "SUSP"

    list_res = client.get(
        reverse("products:dosage-form-list"),
        {"route_of_administration": "Oral"},
    )
    assert list_res.status_code == status.HTTP_200_OK
    assert list_res.json()["count"] == 1
