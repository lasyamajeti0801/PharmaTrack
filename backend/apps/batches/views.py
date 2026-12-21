"""API views for medicine batch registration and traceability."""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.permissions import SAFE_METHODS
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import RoleChoices
from apps.accounts.permissions import roles_or_auditor_readonly
from apps.inventory.services import StockOperationError

from .filters import MedicineBatchFilter
from .models import MedicineBatch
from .serializers import MedicineBatchSerializer
from .services import register_batch


@extend_schema(tags=["Batches"])
class MedicineBatchViewSet(viewsets.ModelViewSet):
    """Register, inspect, and manage pharmaceutical production batches."""

    queryset = (
        MedicineBatch.objects.select_related("medicine", "warehouse", "location")
        .all()
        .order_by("expiry_date", "created_at")
    )
    serializer_class = MedicineBatchSerializer
    filterset_class = MedicineBatchFilter
    search_fields = ["batch_number", "medicine__sku", "medicine__brand_name", "warehouse__code"]
    ordering_fields = ["expiry_date", "manufacturing_date", "quantity_remaining", "created_at"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [
                roles_or_auditor_readonly(
                    RoleChoices.WAREHOUSE_MANAGER,
                    RoleChoices.PHARMACIST,
                    RoleChoices.QC_OFFICER,
                    RoleChoices.SUPPLIER,
                )()
            ]
        return [
            roles_or_auditor_readonly(
                RoleChoices.WAREHOUSE_MANAGER,
                RoleChoices.PHARMACIST,
                RoleChoices.QC_OFFICER,
            )()
        ]

    def create(self, request: Request, *args: object, **kwargs: object) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            batch = register_batch(
                batch_number=data["batch_number"],
                medicine=data["medicine"],
                warehouse=data["warehouse"],
                location=data.get("location"),
                manufacturing_date=data["manufacturing_date"],
                expiry_date=data["expiry_date"],
                initial_quantity=data["initial_quantity"],
                certificate_of_analysis=data.get("certificate_of_analysis", ""),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        output = self.get_serializer(batch)
        return Response(output.data, status=status.HTTP_201_CREATED)
