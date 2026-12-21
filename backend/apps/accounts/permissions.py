"""DRF permission classes enforcing PharmaTrack's 8-role RBAC model."""

from __future__ import annotations

from collections.abc import Iterable

from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from .models import RoleChoices


class HasRole(BasePermission):
    """Allow access only to authenticated active users with a permitted role."""

    allowed_roles: frozenset[str] = frozenset()

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False
        if getattr(user, "is_superuser", False) or user.role == RoleChoices.SUPER_ADMIN:
            return True
        return user.role in self.allowed_roles


def require_roles(*roles: str) -> type[HasRole]:
    """Build a DRF permission class restricting access to the given roles."""
    role_set = frozenset(roles)

    class _RolePermission(HasRole):
        allowed_roles = role_set

    _RolePermission.__name__ = f"HasRole_{'_'.join(sorted(role_set))}"
    return _RolePermission


class ReadOnlyForAuditor(BasePermission):
    """Grant Auditors read-only access while restricting mutations to writer roles."""

    writer_roles: frozenset[str] = frozenset()

    def has_permission(self, request: Request, view: APIView) -> bool:
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False
        if getattr(user, "is_superuser", False) or user.role == RoleChoices.SUPER_ADMIN:
            return True
        if request.method in SAFE_METHODS and user.role == RoleChoices.AUDITOR:
            return True
        return user.role in self.writer_roles


def roles_or_auditor_readonly(*writer_roles: str) -> type[ReadOnlyForAuditor]:
    """Factory creating a permission allowing writer_roles full access and auditors read-only."""
    writers = frozenset(writer_roles)

    class _WriterOrAuditorReadOnly(ReadOnlyForAuditor):
        writer_roles = writers

    return _WriterOrAuditorReadOnly


def user_has_any_role(user: object, roles: Iterable[str]) -> bool:
    """Helper checking whether a user holds any of the specified roles."""
    if not getattr(user, "is_authenticated", False):
        return False
    role = getattr(user, "role", None)
    return role == RoleChoices.SUPER_ADMIN or role in set(roles)


IsSuperAdmin = require_roles(RoleChoices.SUPER_ADMIN)
IsPharmacist = require_roles(RoleChoices.PHARMACIST)
IsWarehouseManager = require_roles(RoleChoices.WAREHOUSE_MANAGER)
IsSupplier = require_roles(RoleChoices.SUPPLIER)
IsDistributor = require_roles(RoleChoices.DISTRIBUTOR)
IsFinanceManager = require_roles(RoleChoices.FINANCE_MANAGER)
IsQCOfficer = require_roles(RoleChoices.QC_OFFICER)
IsAuditor = require_roles(RoleChoices.AUDITOR)
