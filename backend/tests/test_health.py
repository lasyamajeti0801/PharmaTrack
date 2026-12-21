"""Tests for core Django foundation and health endpoint."""

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_check_returns_healthy() -> None:
    """Verify health endpoint returns 200 OK and database status."""
    client = APIClient()
    url = reverse("core:health-check")
    response = client.get(url)

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {
        "status": "healthy",
        "service": "pharmatrack-backend",
        "database": "ok",
    }
