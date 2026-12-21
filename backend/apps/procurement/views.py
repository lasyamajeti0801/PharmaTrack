"""API views for supplier registration, approval, and procurement workflows."""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import RoleChoices
from apps.accounts.permissions import roles_or_auditor_readonly
from apps.core.responses import success_response
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification

from .models import PurchaseRequisition, RequisitionStatus, Supplier, SupplierMedicine
from .serializers import (
    PurchaseRequisitionSerializer,
    SupplierMedicineSerializer,
    SupplierSerializer,
)


@extend_schema(tags=["Suppliers"])
class SupplierViewSet(viewsets.ModelViewSet):
    """Register, approve, search, and manage pharmaceutical suppliers."""

    queryset = Supplier.objects.prefetch_related("catalog_items").all()
    serializer_class = SupplierSerializer
    search_fields = ["code", "name", "license_number", "city", "country", "email"]
    filterset_fields = ["is_approved", "is_active", "country"]
    ordering_fields = ["name", "code", "reliability_score", "lead_time_days", "created_at"]

    def get_permissions(self):
        if self.action in ("approve", "suspend"):
            return [
                roles_or_auditor_readonly(
                    RoleChoices.PHARMACIST,
                    RoleChoices.QC_OFFICER,
                )()
            ]
        if self.request.method in SAFE_METHODS:
            return [
                roles_or_auditor_readonly(
                    RoleChoices.PHARMACIST,
                    RoleChoices.WAREHOUSE_MANAGER,
                    RoleChoices.QC_OFFICER,
                    RoleChoices.FINANCE_MANAGER,
                    RoleChoices.SUPPLIER,
                )()
            ]
        return [
            roles_or_auditor_readonly(
                RoleChoices.PHARMACIST,
                RoleChoices.WAREHOUSE_MANAGER,
                RoleChoices.QC_OFFICER,
                RoleChoices.SUPPLIER,
            )()
        ]

    @action(detail=True, methods=["post"])
    def approve(self, request: Request, pk: str | None = None) -> Response:
        supplier = self.get_object()
        supplier.is_approved = True
        supplier.is_active = True
        supplier.save(update_fields=["is_approved", "is_active", "updated_at"])
        emit_notification(
            title=f"Supplier approved: {supplier.code}",
            message=f"{supplier.name} ({supplier.license_number}) was approved for procurement.",
            category=NotificationCategory.SYSTEM,
            severity=NotificationSeverity.INFO,
            target_role=RoleChoices.PHARMACIST,
            reference_key=f"supplier-approved:{supplier.id}",
        )
        return success_response(
            data=self.get_serializer(supplier).data,
            message=f"Supplier {supplier.code} approved.",
        )

    @action(detail=True, methods=["post"])
    def suspend(self, request: Request, pk: str | None = None) -> Response:
        supplier = self.get_object()
        supplier.is_approved = False
        supplier.is_active = False
        supplier.save(update_fields=["is_approved", "is_active", "updated_at"])
        return success_response(
            data=self.get_serializer(supplier).data,
            message=f"Supplier {supplier.code} suspended.",
        )


@extend_schema(tags=["Supplier Offerings"])
class SupplierMedicineViewSet(viewsets.ModelViewSet):
    """Manage supplier-to-medicine pricing and lead-time agreements."""

    queryset = SupplierMedicine.objects.select_related("supplier", "medicine").all()
    serializer_class = SupplierMedicineSerializer
    filterset_fields = ["supplier", "medicine", "is_preferred"]
    search_fields = ["supplier__code", "supplier__name", "medicine__sku", "medicine__brand_name"]
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.PHARMACIST,
            RoleChoices.WAREHOUSE_MANAGER,
            RoleChoices.FINANCE_MANAGER,
            RoleChoices.SUPPLIER,
        )
    ]


@extend_schema(tags=["Purchase Requisitions"])
class PurchaseRequisitionViewSet(viewsets.ModelViewSet):
    """Create, submit, approve, or reject internal purchase requisitions."""

    queryset = (
        PurchaseRequisition.objects.select_related("warehouse", "requested_by", "approved_by")
        .prefetch_related("items", "items__medicine")
        .all()
    )
    serializer_class = PurchaseRequisitionSerializer
    filterset_fields = ["status", "warehouse"]
    search_fields = ["requisition_number", "justification", "warehouse__code"]
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.PHARMACIST,
            RoleChoices.WAREHOUSE_MANAGER,
            RoleChoices.FINANCE_MANAGER,
        )
    ]

    def perform_create(self, serializer: PurchaseRequisitionSerializer) -> None:
        serializer.save(requested_by=self.request.user)

    @action(detail=True, methods=["post"])
    def submit(self, request: Request, pk: str | None = None) -> Response:
        req = self.get_object()
        if req.status != RequisitionStatus.DRAFT:
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "invalid_state",
                        "message": "Only draft requisitions can be submitted.",
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )
        req.status = RequisitionStatus.SUBMITTED
        req.save(update_fields=["status", "updated_at"])
        return success_response(
            data=self.get_serializer(req).data,
            message=f"Requisition {req.requisition_number} submitted for approval.",
        )

    @action(detail=True, methods=["post"])
    def approve(self, request: Request, pk: str | None = None) -> Response:
        req = self.get_object()
        if req.status not in (RequisitionStatus.DRAFT, RequisitionStatus.SUBMITTED):
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "invalid_state",
                        "message": "Requisition cannot be approved from current status.",
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )
        req.status = RequisitionStatus.APPROVED
        req.approved_by = request.user
        req.save(update_fields=["status", "approved_by", "updated_at"])
        return success_response(
            data=self.get_serializer(req).data,
            message=f"Requisition {req.requisition_number} approved.",
        )

    @action(detail=True, methods=["post"])
    def reject(self, request: Request, pk: str | None = None) -> Response:
        req = self.get_object()
        if req.status not in (RequisitionStatus.DRAFT, RequisitionStatus.SUBMITTED):
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "invalid_state",
                        "message": "Requisition cannot be rejected from current status.",
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )
        req.status = RequisitionStatus.REJECTED
        req.save(update_fields=["status", "updated_at"])
        return success_response(
            data=self.get_serializer(req).data,
            message=f"Requisition {req.requisition_number} rejected.",
        )
