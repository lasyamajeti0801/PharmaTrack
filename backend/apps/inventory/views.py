"""API views for warehouse registration and inventory operations."""

from __future__ import annotations

from django.db.models import Count, ProtectedError
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.permissions import SAFE_METHODS
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import RoleChoices
from apps.accounts.permissions import roles_or_auditor_readonly

from .models import Warehouse, WarehouseLocation
from .serializers import WarehouseLocationSerializer, WarehouseSerializer


@extend_schema(tags=["Warehouses"])
class WarehouseViewSet(viewsets.ModelViewSet):
    """Register and manage pharmaceutical storage facilities."""

    serializer_class = WarehouseSerializer
    filterset_fields = ["is_active", "supports_cold_chain", "country", "city"]
    search_fields = ["code", "name", "city", "country"]
    ordering_fields = ["name", "code", "capacity_units", "created_at"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [
                roles_or_auditor_readonly(
                    RoleChoices.WAREHOUSE_MANAGER,
                    RoleChoices.PHARMACIST,
                    RoleChoices.QC_OFFICER,
                    RoleChoices.DISTRIBUTOR,
                )()
            ]
        return [roles_or_auditor_readonly(RoleChoices.WAREHOUSE_MANAGER)()]

    def get_queryset(self):
        return (
            Warehouse.objects.select_related("manager")
            .annotate(location_count=Count("locations"))
            .order_by("name")
        )

    def destroy(self, request: Request, *args: object, **kwargs: object) -> Response:
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "warehouse_in_use",
                        "message": "Cannot delete a warehouse with active inventory records.",
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )


@extend_schema(tags=["Warehouse Locations"])
class WarehouseLocationViewSet(viewsets.ModelViewSet):
    """Manage storage zones, cold rooms, and quarantine bins within warehouses."""

    queryset = (
        WarehouseLocation.objects.select_related("warehouse")
        .all()
        .order_by("warehouse__code", "code")
    )
    serializer_class = WarehouseLocationSerializer
    filterset_fields = ["warehouse", "storage_condition", "is_quarantine_zone", "is_active"]
    search_fields = ["code", "zone_name", "warehouse__code", "warehouse__name"]
    ordering_fields = ["code", "max_capacity", "created_at"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [
                roles_or_auditor_readonly(
                    RoleChoices.WAREHOUSE_MANAGER,
                    RoleChoices.PHARMACIST,
                    RoleChoices.QC_OFFICER,
                )()
            ]
        return [
            roles_or_auditor_readonly(
                RoleChoices.WAREHOUSE_MANAGER,
                RoleChoices.QC_OFFICER,
            )()
        ]
