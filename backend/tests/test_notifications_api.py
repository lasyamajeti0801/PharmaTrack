"""Tests for Task 091 centralized notification management API."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification

User = get_user_model()


@pytest.mark.django_db
def test_notification_role_filtering_counts_and_acknowledgement():
    warehouse_user = User.objects.create_user(
        email="wh091@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Warehouse",
        last_name="Lead",
        role=RoleChoices.WAREHOUSE_MANAGER,
        is_active=True,
    )
    finance_user = User.objects.create_user(
        email="fin091@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Finance",
        last_name="Lead",
        role=RoleChoices.FINANCE_MANAGER,
        is_active=True,
    )

    n1 = emit_notification(
        title="Low Stock: Amoxicillin",
        message="Stock dropped below reorder level.",
        category=NotificationCategory.LOW_STOCK,
        severity=NotificationSeverity.WARNING,
        target_role=RoleChoices.WAREHOUSE_MANAGER,
        reference_key="low-091-1",
    )
    emit_notification(
        title="Compressor Failure",
        message="Freezer bay exceeded 8C.",
        category=NotificationCategory.COLD_CHAIN,
        severity=NotificationSeverity.CRITICAL,
        target_role=RoleChoices.WAREHOUSE_MANAGER,
        reference_key="cold-091-2",
    )
    emit_notification(
        title="Invoice Overdue",
        message="Customer invoice 30d overdue.",
        category=NotificationCategory.ORDER,
        severity=NotificationSeverity.INFO,
        target_role=RoleChoices.FINANCE_MANAGER,
        reference_key="fin-091-3",
    )

    client = APIClient()
    client.force_authenticate(user=warehouse_user)

    list_res = client.get("/api/v1/notifications/")
    assert list_res.status_code == status.HTTP_200_OK
    assert list_res.data["count"] == 2

    count_res = client.get("/api/v1/notifications/unread-count/")
    assert count_res.status_code == status.HTTP_200_OK
    assert count_res.data["data"]["unread_count"] == 2
    assert count_res.data["data"]["critical_unread"] == 1

    mark_one = client.post(f"/api/v1/notifications/{n1.id}/mark-read/")
    assert mark_one.status_code == status.HTTP_200_OK
    assert mark_one.data["data"]["is_read"] is True

    mark_all = client.post("/api/v1/notifications/mark-all-read/")
    assert mark_all.status_code == status.HTTP_200_OK
    assert mark_all.data["data"]["updated_count"] == 1

    after_count = client.get("/api/v1/notifications/unread-count/")
    assert after_count.data["data"]["unread_count"] == 0

    # Finance user's notification remains unread and scoped to finance
    client.force_authenticate(user=finance_user)
    fin_count = client.get("/api/v1/notifications/unread-count/")
    assert fin_count.data["data"]["unread_count"] == 1
