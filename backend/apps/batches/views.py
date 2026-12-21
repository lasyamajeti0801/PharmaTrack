"""API views for medicine batch registration and traceability."""

from __future__ import annotations

from datetime import date, timedelta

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

from .filters import MedicineBatchFilter
from .models import (
    BatchStatus,
    DamagedStockReport,
    ExpiryAlertConfig,
    MedicineBatch,
    MedicineRecall,
)
from .serializers import (
    DamagedStockReportSerializer,
    ExpiryAlertConfigSerializer,
    FEFOAllocationSerializer,
    MedicineBatchSerializer,
    MedicineRecallSerializer,
    QuarantineBatchSerializer,
)
from .services import (
    allocate_fefo,
    complete_recall,
    issue_recall,
    mark_damage_disposed,
    quarantine_batch,
    quarantine_expired_batches,
    register_batch,
    report_damaged_stock,
    scan_and_notify_expiring_batches,
)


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

    @action(detail=False, methods=["get"])
    def expiring(self, request: Request) -> Response:
        try:
            days = int(request.query_params.get("days", "30"))
        except ValueError:
            days = 30
        days = max(1, min(days, 365))

        today = date.today()
        cutoff = today + timedelta(days=days)
        qs = self.get_queryset().filter(
            status=BatchStatus.ACTIVE,
            quantity_remaining__gt=0,
            expiry_date__gt=today,
            expiry_date__lte=cutoff,
        )
        base_active = self.get_queryset().filter(
            status=BatchStatus.ACTIVE, quantity_remaining__gt=0
        )
        summary = {
            "within_30_days": base_active.filter(
                expiry_date__gt=today, expiry_date__lte=today + timedelta(days=30)
            ).count(),
            "within_60_days": base_active.filter(
                expiry_date__gt=today, expiry_date__lte=today + timedelta(days=60)
            ).count(),
            "within_90_days": base_active.filter(
                expiry_date__gt=today, expiry_date__lte=today + timedelta(days=90)
            ).count(),
            "expired_count": self.get_queryset()
            .filter(quantity_remaining__gt=0, expiry_date__lte=today)
            .count(),
        }
        return success_response(
            data={
                "window_days": days,
                "summary": summary,
                "count": qs.count(),
                "batches": self.get_serializer(qs, many=True).data,
            }
        )

    @action(detail=False, methods=["get"])
    def expired(self, request: Request) -> Response:
        today = date.today()
        qs = self.get_queryset().filter(quantity_remaining__gt=0, expiry_date__lte=today)
        return success_response(
            data={"count": qs.count(), "batches": self.get_serializer(qs, many=True).data}
        )

    @action(detail=False, methods=["post"])
    def scan_expiry(self, request: Request) -> Response:
        result = scan_and_notify_expiring_batches()
        return success_response(data=result, message="Expiry notification scan completed.")

    @action(detail=True, methods=["post"])
    def quarantine(self, request: Request, pk: str | None = None) -> Response:
        batch = self.get_object()
        serializer = QuarantineBatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            updated = quarantine_batch(
                batch,
                reason=serializer.validated_data["reason"],
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(updated).data,
            message=f"Batch {updated.batch_number} quarantined.",
        )

    @action(detail=False, methods=["post"], url_path="quarantine-expired")
    def quarantine_expired(self, request: Request) -> Response:
        result = quarantine_expired_batches(performed_by=request.user)
        return success_response(
            data=result,
            message="Expired batches quarantined successfully.",
        )

    @action(detail=False, methods=["post"], url_path="allocate-fefo")
    def allocate_fefo_action(self, request: Request) -> Response:
        serializer = FEFOAllocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            result = allocate_fefo(
                medicine=data["medicine"],
                warehouse=data["warehouse"],
                quantity=data["quantity"],
                reference_number=data["reference_number"],
                reason=data["reason"],
                commit=data["commit"],
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=result,
            message="FEFO allocation computed successfully.",
        )


@extend_schema(tags=["Expiry Alert Rules"])
class ExpiryAlertConfigViewSet(viewsets.ModelViewSet):
    """Manage configurable expiry lead-time alert thresholds."""

    queryset = ExpiryAlertConfig.objects.select_related("category").all()
    serializer_class = ExpiryAlertConfigSerializer
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.PHARMACIST,
            RoleChoices.WAREHOUSE_MANAGER,
            RoleChoices.QC_OFFICER,
        )
    ]


@extend_schema(tags=["Recalls"])
class MedicineRecallViewSet(viewsets.ModelViewSet):
    """Issue, track, and complete medicine recall workflows."""

    queryset = (
        MedicineRecall.objects.select_related("medicine", "initiated_by")
        .prefetch_related("batches")
        .all()
    )
    serializer_class = MedicineRecallSerializer
    search_fields = ["recall_number", "medicine__sku", "medicine__brand_name", "reason"]
    filterset_fields = ["severity", "status", "medicine"]
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.QC_OFFICER,
            RoleChoices.PHARMACIST,
            RoleChoices.WAREHOUSE_MANAGER,
        )
    ]

    def create(self, request: Request, *args: object, **kwargs: object) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            recall = issue_recall(
                recall_number=data["recall_number"],
                medicine=data["medicine"],
                reason=data["reason"],
                severity=data.get("severity", "class_i"),
                regulatory_authority=data.get("regulatory_authority", ""),
                batches=data.get("batches"),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return Response(self.get_serializer(recall).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def complete(self, request: Request, pk: str | None = None) -> Response:
        recall = complete_recall(self.get_object())
        return success_response(
            data=self.get_serializer(recall).data,
            message=f"Recall {recall.recall_number} marked completed.",
        )


@extend_schema(tags=["Damaged Stock"])
class DamagedStockReportViewSet(viewsets.ModelViewSet):
    """Report and dispose of damaged pharmaceutical stock."""

    queryset = DamagedStockReport.objects.select_related(
        "batch", "batch__medicine", "warehouse", "reported_by"
    ).all()
    serializer_class = DamagedStockReportSerializer
    search_fields = ["report_number", "batch__batch_number", "batch__medicine__sku", "notes"]
    filterset_fields = ["cause", "disposal_status", "warehouse", "batch"]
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
            report = report_damaged_stock(
                report_number=data["report_number"],
                batch=data["batch"],
                quantity_damaged=data["quantity_damaged"],
                cause=data.get("cause", "physical_breakage"),
                notes=data.get("notes", ""),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return Response(self.get_serializer(report).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def dispose(self, request: Request, pk: str | None = None) -> Response:
        report = mark_damage_disposed(self.get_object())
        return success_response(
            data=self.get_serializer(report).data,
            message=f"Damage report {report.report_number} marked disposed.",
        )
