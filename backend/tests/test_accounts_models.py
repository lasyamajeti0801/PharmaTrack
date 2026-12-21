"""Tests for custom User, Role, and Permission models."""

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError

from apps.accounts.models import Permission, Role, RoleChoices

User = get_user_model()


@pytest.mark.django_db
def test_create_user_normalizes_email_and_defaults_role() -> None:
    """Verify email normalization, UUID PK, and default pharmacist role."""
    user = User.objects.create_user(
        email="Pharmacist.One@PharmaTrack.IO",
        password="StrongPassword123!",
        first_name="Asha",
        last_name="Rao",
    )
    assert user.email == "pharmacist.one@pharmatrack.io"
    assert user.role == RoleChoices.PHARMACIST
    assert user.full_name == "Asha Rao"
    assert user.check_password("StrongPassword123!")
    assert user.is_superuser is False


@pytest.mark.django_db
def test_create_superuser_assigns_super_admin_role() -> None:
    """Verify superuser creation sets super_admin role and verified flags."""
    admin = User.objects.create_superuser(
        email="admin@pharmatrack.io",
        password="AdminPassword123!",
        first_name="System",
        last_name="Admin",
    )
    assert admin.role == RoleChoices.SUPER_ADMIN
    assert admin.is_staff is True
    assert admin.is_superuser is True
    assert admin.is_verified is True


@pytest.mark.django_db
def test_duplicate_email_raises_integrity_error() -> None:
    """Verify email uniqueness constraint is enforced at DB level."""
    User.objects.create_user(email="dup@pharmatrack.io", password="Password123!")
    with pytest.raises(IntegrityError):
        User.objects.create_user(email="dup@pharmatrack.io", password="Password123!")


@pytest.mark.django_db
def test_role_and_permission_relationships() -> None:
    """Verify normalized Role and Permission M2M linkage."""
    perm = Permission.objects.create(
        code="inventory.adjust",
        name="Adjust Inventory",
        module="inventory",
    )
    role = Role.objects.create(
        slug=RoleChoices.WAREHOUSE_MANAGER,
        display_name="Warehouse Manager",
    )
    role.permissions.add(perm)

    user = User.objects.create_user(
        email="wh@pharmatrack.io",
        password="Password123!",
        role=RoleChoices.WAREHOUSE_MANAGER,
        role_profile=role,
    )
    assert user.role_profile == role
    assert role.permissions.filter(code="inventory.adjust").exists()
