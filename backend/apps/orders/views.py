"""API views for pharmacy customers, sales orders, and distribution."""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import RoleChoices
from apps.accounts.permissions import roles_or_auditor_readonly
from apps.core.responses import success_response

from .models import PharmacyCustomer
from .serializers import PharmacyCustomerSerializer


@extend_schema(tags=["Pharmacy Customers"])
class PharmacyCustomerViewSet(viewsets.ModelViewSet):
    """Register, verify, and manage institutional pharmacy customer accounts."""

    queryset = PharmacyCustomer.objects.all()
    serializer_class = PharmacyCustomerSerializer
    filterset_fields = ["customer_type", "is_verified", "is_active", "country"]
    search_fields = ["code", "name", "pharmacy_license", "city", "email"]
    ordering_fields = ["name", "code", "credit_limit", "created_at"]

    def get_permissions(self):
        if self.action in ("verify", "deactivate"):
            return [
                roles_or_auditor_readonly(
                    RoleChoices.PHARMACIST,
                    RoleChoices.FINANCE_MANAGER,
                )()
            ]
        if self.request.method in SAFE_METHODS:
            return [
                roles_or_auditor_readonly(
                    RoleChoices.PHARMACIST,
                    RoleChoices.WAREHOUSE_MANAGER,
                    RoleChoices.DISTRIBUTOR,
                    RoleChoices.FINANCE_MANAGER,
                )()
            ]
        return [
            roles_or_auditor_readonly(
                RoleChoices.PHARMACIST,
                RoleChoices.FINANCE_MANAGER,
            )()
        ]

    @action(detail=True, methods=["post"])
    def verify(self, request: Request, pk: str | None = None) -> Response:
        customer = self.get_object()
        customer.is_verified = True
        customer.is_active = True
        customer.save(update_fields=["is_verified", "is_active", "updated_at"])
        return success_response(
            data=self.get_serializer(customer).data,
            message=f"Customer {customer.code} license verified.",
        )

    @action(detail=True, methods=["post"])
    def deactivate(self, request: Request, pk: str | None = None) -> Response:
        customer = self.get_object()
        customer.is_active = False
        customer.save(update_fields=["is_active", "updated_at"])
        return success_response(
            data=self.get_serializer(customer).data,
            message=f"Customer {customer.code} deactivated.",
        )
