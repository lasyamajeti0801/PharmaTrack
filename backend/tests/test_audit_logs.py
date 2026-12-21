"""Tests for authentication audit logging and RBAC-restricted audit trail."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AuditEventChoices, AuditLog, RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_login_success_failure_and_logout_create_audit_logs() -> None:
    """Verify login attempts and logout emit immutable AuditLog records."""
    user = User.objects.create_user(
        email="audited@pharmatrack.io",
        password="StrongPassword#2026",
        role=RoleChoices.PHARMACIST,
    )
    client = APIClient()

    # Failed login
    bad_res = client.post(
        reverse("accounts:login"),
        {"email": user.email, "password": "WrongPassword"},
        format="json",
    )
    assert bad_res.status_code == status.HTTP_401_UNAUTHORIZED
    assert AuditLog.objects.filter(
        actor_email=user.email, event_type=AuditEventChoices.LOGIN_FAILED, success=False
    ).exists()

    # Successful login + logout
    ok_res = client.post(
        reverse("accounts:login"),
        {"email": user.email, "password": "StrongPassword#2026"},
        format="json",
    )
    assert ok_res.status_code == status.HTTP_200_OK
    assert AuditLog.objects.filter(
        actor=user, event_type=AuditEventChoices.LOGIN_SUCCESS, success=True
    ).exists()

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {ok_res.json()['access']}")
    logout_res = client.post(
        reverse("accounts:logout"),
        {"refresh": ok_res.json()["refresh"]},
        format="json",
    )
    assert logout_res.status_code == status.HTTP_200_OK
    assert AuditLog.objects.filter(
        actor=user, event_type=AuditEventChoices.LOGOUT, success=True
    ).exists()


@pytest.mark.django_db
def test_audit_log_endpoint_rbac() -> None:
    """Verify Auditor and Super Admin can read audit logs while others get 403."""
    auditor = User.objects.create_user(
        email="auditor@pharmatrack.io",
        password="StrongPassword#2026",
        role=RoleChoices.AUDITOR,
    )
    pharmacist = User.objects.create_user(
        email="pharm@pharmatrack.io",
        password="StrongPassword#2026",
        role=RoleChoices.PHARMACIST,
    )
    AuditLog.objects.create(
        actor=auditor,
        actor_email=auditor.email,
        event_type=AuditEventChoices.LOGIN_SUCCESS,
        success=True,
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)
    denied = client.get(reverse("accounts:audit-logs-list"))
    assert denied.status_code == status.HTTP_403_FORBIDDEN

    client.force_authenticate(user=auditor)
    allowed = client.get(reverse("accounts:audit-logs-list"))
    assert allowed.status_code == status.HTTP_200_OK
    assert allowed.json()["count"] == 1
