"""Tests for Role-Based Access Control permissions and role seeding."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.request import Request
from rest_framework.test import APIClient, APIRequestFactory

from apps.accounts.models import Role, RoleChoices
from apps.accounts.permissions import (
    IsFinanceManager,
    IsSuperAdmin,
    require_roles,
    roles_or_auditor_readonly,
)

User = get_user_model()


@pytest.mark.django_db
def test_seed_rbac_populates_all_eight_roles() -> None:
    """Verify seed_rbac creates all 8 roles with mapped permissions."""
    call_command("seed_rbac")
    assert Role.objects.count() == 8
    super_admin_role = Role.objects.get(slug=RoleChoices.SUPER_ADMIN)
    auditor_role = Role.objects.get(slug=RoleChoices.AUDITOR)
    assert super_admin_role.permissions.count() == 14
    assert auditor_role.permissions.filter(code="audit.view").exists()
    assert not auditor_role.permissions.filter(code="users.manage").exists()


@pytest.mark.django_db
def test_permission_classes_enforce_roles_and_auditor_readonly() -> None:
    """Verify DRF permission classes allow authorized roles and restrict others."""
    factory = APIRequestFactory()
    finance = User.objects.create_user(
        email="fin@pharmatrack.io", password="Pw123456!", role=RoleChoices.FINANCE_MANAGER
    )
    auditor = User.objects.create_user(
        email="aud@pharmatrack.io", password="Pw123456!", role=RoleChoices.AUDITOR
    )
    admin = User.objects.create_user(
        email="sa@pharmatrack.io", password="Pw123456!", role=RoleChoices.SUPER_ADMIN
    )

    fin_perm = IsFinanceManager()
    sa_perm = IsSuperAdmin()
    inv_perm = require_roles(RoleChoices.WAREHOUSE_MANAGER, RoleChoices.PHARMACIST)()
    audit_ro_perm = roles_or_auditor_readonly(RoleChoices.FINANCE_MANAGER)()

    req_get = Request(factory.get("/"))
    req_post = Request(factory.post("/"))

    req_get.user = finance
    assert fin_perm.has_permission(req_get, None) is True
    assert sa_perm.has_permission(req_get, None) is False
    assert inv_perm.has_permission(req_get, None) is False

    req_get.user = auditor
    req_post.user = auditor
    assert audit_ro_perm.has_permission(req_get, None) is True
    assert audit_ro_perm.has_permission(req_post, None) is False

    req_post.user = admin
    assert sa_perm.has_permission(req_post, None) is True
    assert inv_perm.has_permission(req_post, None) is True


@pytest.mark.django_db
def test_my_permissions_endpoint_returns_role_matrix() -> None:
    """Verify /auth/permissions/ returns authenticated user's role permissions."""
    user = User.objects.create_user(
        email="qc@pharmatrack.io",
        password="StrongPassword123!",
        role=RoleChoices.QC_OFFICER,
    )
    client = APIClient()
    client.force_authenticate(user=user)

    res = client.get(reverse("accounts:my-permissions"))
    assert res.status_code == status.HTTP_200_OK
    data = res.json()["data"]
    assert data["role"] == RoleChoices.QC_OFFICER
    assert "qc.manage" in data["permissions"]
