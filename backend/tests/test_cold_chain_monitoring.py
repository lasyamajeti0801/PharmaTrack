"""Tests for Task 089 cold-chain monitoring and temperature excursion alerting."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.inventory.models import Warehouse
from apps.notifications.models import Notification, NotificationCategory, NotificationSeverity

User = get_user_model()


@pytest.mark.django_db
def test_cold_chain_temperature_reading_triggers_critical_excursion_alerts():
    qc = User.objects.create_user(
        email="qc089@pharmatrack.test",
        password="StrongPassword123!",
        first_name="QC",
        last_name="Officer",
        role=RoleChoices.QC_OFFICER,
        is_active=True,
    )
    warehouse = Warehouse.objects.create(
        code="WH-COLD-089",
        name="Cryo Vault 089",
        city="Boston",
        state="MA",
        country="USA",
        supports_cold_chain=True,
    )

    client = APIClient()
    client.force_authenticate(user=qc)

    ok_reading = client.post(
        "/api/v1/temperature-logs/",
        {
            "warehouse": str(warehouse.id),
            "sensor_id": "sns-fridge-01",
            "temperature_celsius": "4.80",
            "humidity_pct": "45.00",
        },
        format="json",
    )
    assert ok_reading.status_code == status.HTTP_201_CREATED
    assert ok_reading.data["sensor_id"] == "SNS-FRIDGE-01"
    assert ok_reading.data["is_excursion"] is False

    bad_reading = client.post(
        "/api/v1/temperature-logs/",
        {
            "warehouse": str(warehouse.id),
            "sensor_id": "sns-fridge-01",
            "temperature_celsius": "11.40",
            "notes": "Compressor fault alert",
        },
        format="json",
    )
    assert bad_reading.status_code == status.HTTP_201_CREATED
    assert bad_reading.data["is_excursion"] is True
    assert (
        Notification.objects.filter(
            category=NotificationCategory.COLD_CHAIN,
            severity=NotificationSeverity.CRITICAL,
            reference_key__startswith=f"temp-excursion:{bad_reading.data['id']}:",
        ).count()
        == 2
    )

    summary = client.get("/api/v1/temperature-logs/summary/")
    assert summary.status_code == status.HTTP_200_OK
    assert summary.data["data"]["total_readings"] == 2
    assert summary.data["data"]["excursion_count"] == 1
    assert summary.data["data"]["compliance_rate_pct"] == 50.0
