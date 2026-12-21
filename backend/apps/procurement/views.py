"""API views for supplier registration, approval, and procurement workflows."""

from __future__ import annotations

import csv
from datetime import date, timedelta
from io import StringIO

from django.db import transaction
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import RoleChoices
from apps.accounts.permissions import roles_or_auditor_readonly
from apps.core.responses import success_response
from apps.inventory.services import StockOperationError
from apps.notifications.models import NotificationCategory, NotificationSeverity
from apps.notifications.services import emit_notification

from .models import (
    GoodsReceipt,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseRequisition,
    RequisitionStatus,
    Supplier,
    SupplierMedicine,
    SupplierPayment,
)
from .serializers import (
    GeneratePOFromRequisitionSerializer,
    GoodsReceiptSerializer,
    PurchaseOrderSerializer,
    PurchaseRequisitionSerializer,
    SupplierMedicineSerializer,
    SupplierPaymentSerializer,
    SupplierSerializer,
)
from .services import (
    approve_purchase_order,
    cancel_purchase_order,
    compute_all_supplier_analytics,
    compute_procurement_report,
    compute_supplier_performance,
    dispatch_purchase_order,
    receive_goods,
    record_supplier_payment,
    submit_purchase_order,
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

    @action(detail=True, methods=["get"])
    def performance(self, request: Request, pk: str | None = None) -> Response:
        supplier = self.get_object()
        return success_response(data=compute_supplier_performance(supplier))

    @action(detail=False, methods=["get"])
    def analytics(self, request: Request) -> Response:
        scorecards = compute_all_supplier_analytics()
        return success_response(data={"count": len(scorecards), "suppliers": scorecards})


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


@extend_schema(tags=["Purchase Orders"])
class PurchaseOrderViewSet(viewsets.ModelViewSet):
    """Generate and inspect supplier Purchase Orders."""

    queryset = (
        PurchaseOrder.objects.select_related(
            "supplier", "warehouse", "requisition", "created_by", "approved_by"
        )
        .prefetch_related("items", "items__medicine")
        .all()
    )
    serializer_class = PurchaseOrderSerializer
    filterset_fields = ["status", "supplier", "warehouse"]
    search_fields = ["po_number", "supplier__code", "supplier__name", "warehouse__code"]
    def get_permissions(self):
        if self.action == "approve":
            return [
                roles_or_auditor_readonly(
                    RoleChoices.PHARMACIST,
                    RoleChoices.FINANCE_MANAGER,
                )()
            ]
        return [
            roles_or_auditor_readonly(
                RoleChoices.PHARMACIST,
                RoleChoices.WAREHOUSE_MANAGER,
                RoleChoices.FINANCE_MANAGER,
                RoleChoices.SUPPLIER,
            )()
        ]

    def perform_create(self, serializer: PurchaseOrderSerializer) -> None:
        serializer.save(created_by=self.request.user)

    @action(detail=False, methods=["post"], url_path="from-requisition")
    @transaction.atomic
    def from_requisition(self, request: Request) -> Response:
        serializer = GeneratePOFromRequisitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        req: PurchaseRequisition = data["requisition"]
        supplier: Supplier = data["supplier"]

        if req.status != RequisitionStatus.APPROVED:
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "requisition_not_approved",
                        "message": "Only approved requisitions can be converted into a PO.",
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )

        expected = data.get("expected_delivery_date") or (
            date.today() + timedelta(days=supplier.lead_time_days)
        )
        po = PurchaseOrder.objects.create(
            po_number=data["po_number"],
            supplier=supplier,
            warehouse=req.warehouse,
            requisition=req,
            expected_delivery_date=expected,
            notes=data.get("notes", ""),
            created_by=request.user,
        )
        offerings = {
            item.medicine_id: item.unit_cost
            for item in SupplierMedicine.objects.filter(supplier=supplier)
        }
        for req_item in req.items.select_related("medicine").all():
            unit_cost = offerings.get(req_item.medicine_id, req_item.estimated_unit_cost)
            PurchaseOrderItem.objects.create(
                purchase_order=po,
                medicine=req_item.medicine,
                quantity_ordered=req_item.quantity_requested,
                unit_cost=unit_cost,
            )
        po.recalculate_total()
        req.status = RequisitionStatus.CONVERTED
        req.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(po).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def submit(self, request: Request, pk: str | None = None) -> Response:
        try:
            po = submit_purchase_order(self.get_object())
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(po).data,
            message=f"Purchase order {po.po_number} submitted for approval.",
        )

    @action(detail=True, methods=["post"])
    def approve(self, request: Request, pk: str | None = None) -> Response:
        try:
            po = approve_purchase_order(self.get_object(), approved_by=request.user)
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(po).data,
            message=f"Purchase order {po.po_number} approved.",
        )

    @action(detail=True, methods=["post"], url_path="dispatch")
    def dispatch_to_supplier(self, request: Request, pk: str | None = None) -> Response:
        try:
            po = dispatch_purchase_order(self.get_object())
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(po).data,
            message=f"Purchase order {po.po_number} dispatched to supplier.",
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk: str | None = None) -> Response:
        try:
            po = cancel_purchase_order(self.get_object())
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(po).data,
            message=f"Purchase order {po.po_number} cancelled.",
        )

    @action(detail=False, methods=["get"])
    def report(self, request: Request) -> Response:
        data = compute_procurement_report(
            start_date=request.query_params.get("start_date"),
            end_date=request.query_params.get("end_date"),
        )
        return success_response(data=data)

    @action(detail=False, methods=["get"], url_path="export-csv")
    def export_csv(self, request: Request) -> HttpResponse:
        report_data = compute_procurement_report(
            start_date=request.query_params.get("start_date"),
            end_date=request.query_params.get("end_date"),
        )
        buffer = StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "po_number",
                "supplier_code",
                "supplier_name",
                "warehouse_code",
                "status",
                "total_amount",
                "paid_amount",
                "balance_due",
                "created_at",
            ]
        )
        for row in report_data["orders"]:
            writer.writerow(
                [
                    row["po_number"],
                    row["supplier_code"],
                    row["supplier_name"],
                    row["warehouse_code"],
                    row["status"],
                    row["total_amount"],
                    row["paid_amount"],
                    row["balance_due"],
                    row["created_at"],
                ]
            )
        response = HttpResponse(buffer.getvalue(), content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="procurement_report.csv"'
        return response


@extend_schema(tags=["Goods Receipts"])
class GoodsReceiptViewSet(viewsets.ModelViewSet):
    """Record inbound deliveries against Purchase Orders and generate traceable batches."""

    queryset = (
        GoodsReceipt.objects.select_related("purchase_order", "warehouse", "received_by")
        .prefetch_related("items", "items__po_item__medicine", "items__batch")
        .all()
    )
    serializer_class = GoodsReceiptSerializer
    filterset_fields = ["purchase_order", "warehouse", "status"]
    search_fields = ["receipt_number", "purchase_order__po_number", "warehouse__code"]
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.WAREHOUSE_MANAGER,
            RoleChoices.PHARMACIST,
            RoleChoices.QC_OFFICER,
        )
    ]

    def create(self, request: Request, *args: object, **kwargs: object) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            receipt = receive_goods(
                receipt_number=data["receipt_number"],
                purchase_order=data["purchase_order"],
                items_data=data["items"],
                notes=data.get("notes", ""),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return Response(self.get_serializer(receipt).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["Supplier Payments"])
class SupplierPaymentViewSet(viewsets.ModelViewSet):
    """Record and inspect supplier disbursements against Purchase Orders."""

    queryset = SupplierPayment.objects.select_related(
        "purchase_order", "supplier", "recorded_by"
    ).all()
    serializer_class = SupplierPaymentSerializer
    filterset_fields = ["supplier", "purchase_order", "payment_method", "status"]
    search_fields = ["payment_reference", "purchase_order__po_number", "supplier__code"]
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.FINANCE_MANAGER,
            RoleChoices.PHARMACIST,
        )
    ]

    def create(self, request: Request, *args: object, **kwargs: object) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            payment = record_supplier_payment(
                payment_reference=data["payment_reference"],
                purchase_order=data["purchase_order"],
                amount=data["amount"],
                payment_method=data.get("payment_method", "wire_transfer"),
                notes=data.get("notes", ""),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return Response(self.get_serializer(payment).data, status=status.HTTP_201_CREATED)
