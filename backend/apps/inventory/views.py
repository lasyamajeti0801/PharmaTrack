"""API views for warehouse registration and inventory operations."""

from __future__ import annotations

import csv
import io

from django.db.models import Count, F, ProtectedError, Sum
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import RoleChoices
from apps.accounts.permissions import roles_or_auditor_readonly
from apps.core.responses import success_response

from .filters import StockTransactionFilter
from .models import InventoryItem, StockTransaction, Warehouse, WarehouseLocation
from .serializers import (
    InventoryItemSerializer,
    StockAdjustmentSerializer,
    StockEntrySerializer,
    StockRemovalSerializer,
    StockTransactionSerializer,
    StockTransferSerializer,
    WarehouseLocationSerializer,
    WarehouseSerializer,
)
from .services import (
    StockOperationError,
    adjust_stock,
    record_stock_entry,
    record_stock_removal,
    transfer_stock,
)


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


@extend_schema(tags=["Inventory"])
class InventoryItemViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only inventory stock levels per medicine, warehouse, and location."""

    queryset = (
        InventoryItem.objects.select_related("medicine", "warehouse", "location")
        .all()
        .order_by("warehouse__code", "medicine__brand_name")
    )
    serializer_class = InventoryItemSerializer
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.WAREHOUSE_MANAGER,
            RoleChoices.PHARMACIST,
            RoleChoices.QC_OFFICER,
        )
    ]
    filterset_fields = ["warehouse", "medicine", "location"]
    search_fields = ["medicine__sku", "medicine__brand_name", "warehouse__code"]

    @action(detail=False, methods=["get"])
    def summary(self, request: Request) -> Response:
        qs = self.get_queryset()
        agg = qs.aggregate(
            total_on_hand=Sum("quantity_on_hand"),
            total_reserved=Sum("reserved_quantity"),
        )
        total_on_hand = agg["total_on_hand"] or 0
        total_reserved = agg["total_reserved"] or 0
        low_stock_count = qs.filter(
            quantity_on_hand__lte=F("reorder_threshold")
        ).count()
        return success_response(
            data={
                "total_records": qs.count(),
                "total_on_hand": total_on_hand,
                "total_reserved": total_reserved,
                "total_available": max(0, total_on_hand - total_reserved),
                "low_stock_count": low_stock_count,
                "active_warehouses": Warehouse.objects.filter(is_active=True).count(),
            }
        )

    @action(detail=False, methods=["get"])
    def low_stock(self, request: Request) -> Response:
        low_items = self.get_queryset().filter(quantity_on_hand__lte=F("reorder_threshold"))
        serializer = InventoryItemSerializer(low_items, many=True)
        return success_response(
            data={"count": low_items.count(), "items": serializer.data},
            message="Low-stock inventory items retrieved.",
        )


@extend_schema(tags=["Inventory"], request=StockEntrySerializer)
class StockEntryView(APIView):
    """Atomically record stock entering a warehouse."""

    permission_classes = [
        roles_or_auditor_readonly(RoleChoices.WAREHOUSE_MANAGER, RoleChoices.PHARMACIST)
    ]

    def post(self, request: Request) -> Response:
        serializer = StockEntrySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            tx = record_stock_entry(
                medicine=data["medicine"],
                warehouse=data["warehouse"],
                location=data.get("location"),
                quantity=data["quantity"],
                reference_number=data.get("reference_number", ""),
                idempotency_key=data.get("idempotency_key") or None,
                reason=data.get("reason", "Stock receipt"),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=StockTransactionSerializer(tx).data,
            message="Stock entry recorded.",
            status_code=status.HTTP_201_CREATED,
        )


@extend_schema(tags=["Inventory"], request=StockRemovalSerializer)
class StockRemovalView(APIView):
    """Atomically deduct available stock from a warehouse inventory balance."""

    permission_classes = [
        roles_or_auditor_readonly(RoleChoices.WAREHOUSE_MANAGER, RoleChoices.PHARMACIST)
    ]

    def post(self, request: Request) -> Response:
        serializer = StockRemovalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            tx = record_stock_removal(
                medicine=data["medicine"],
                warehouse=data["warehouse"],
                location=data.get("location"),
                quantity=data["quantity"],
                reference_number=data.get("reference_number", ""),
                idempotency_key=data.get("idempotency_key") or None,
                reason=data.get("reason", "Stock dispatch"),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=StockTransactionSerializer(tx).data,
            message="Stock removal recorded.",
            status_code=status.HTTP_200_OK,
        )


@extend_schema(tags=["Inventory"], request=StockTransferSerializer)
class StockTransferView(APIView):
    """Atomically transfer stock between warehouses or storage locations."""

    permission_classes = [roles_or_auditor_readonly(RoleChoices.WAREHOUSE_MANAGER)]

    def post(self, request: Request) -> Response:
        serializer = StockTransferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            tx_out, tx_in = transfer_stock(
                medicine=data["medicine"],
                source_warehouse=data["source_warehouse"],
                source_location=data.get("source_location"),
                destination_warehouse=data["destination_warehouse"],
                destination_location=data.get("destination_location"),
                quantity=data["quantity"],
                reference_number=data.get("reference_number", ""),
                idempotency_key=data.get("idempotency_key") or None,
                reason=data.get("reason", "Inter-warehouse stock transfer"),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data={
                "transfer_out": StockTransactionSerializer(tx_out).data,
                "transfer_in": StockTransactionSerializer(tx_in).data,
            },
            message="Inter-warehouse stock transfer completed.",
            status_code=status.HTTP_200_OK,
        )


@extend_schema(tags=["Inventory"], request=StockAdjustmentSerializer)
class StockAdjustmentView(APIView):
    """Apply an audited cycle-count or reconciliation adjustment to inventory."""

    permission_classes = [
        roles_or_auditor_readonly(RoleChoices.WAREHOUSE_MANAGER, RoleChoices.QC_OFFICER)
    ]

    def post(self, request: Request) -> Response:
        serializer = StockAdjustmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            tx = adjust_stock(
                medicine=data["medicine"],
                warehouse=data["warehouse"],
                location=data.get("location"),
                quantity_delta=data["quantity_delta"],
                reason=data["reason"],
                reference_number=data.get("reference_number", ""),
                idempotency_key=data.get("idempotency_key") or None,
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=StockTransactionSerializer(tx).data,
            message="Inventory adjustment recorded.",
            status_code=status.HTTP_200_OK,
        )


@extend_schema(tags=["Inventory History"])
class StockTransactionViewSet(viewsets.ReadOnlyModelViewSet):
    """Immutable inventory transaction ledger with filtering and CSV export."""

    queryset = (
        StockTransaction.objects.select_related("medicine", "warehouse", "performed_by")
        .all()
        .order_by("-created_at")
    )
    serializer_class = StockTransactionSerializer
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.WAREHOUSE_MANAGER,
            RoleChoices.PHARMACIST,
            RoleChoices.QC_OFFICER,
        )
    ]
    filterset_class = StockTransactionFilter
    search_fields = ["medicine__sku", "warehouse__code", "reference_number", "reason"]
    ordering_fields = ["created_at", "quantity_delta", "balance_after"]

    @action(detail=False, methods=["get"])
    def export_csv(self, request: Request) -> HttpResponse:
        qs = self.filter_queryset(self.get_queryset())
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "created_at",
                "transaction_type",
                "medicine_sku",
                "warehouse_code",
                "quantity_delta",
                "balance_after",
                "reference_number",
                "reason",
            ]
        )
        for tx in qs:
            writer.writerow(
                [
                    tx.created_at.isoformat(),
                    tx.transaction_type,
                    tx.medicine.sku,
                    tx.warehouse.code,
                    tx.quantity_delta,
                    tx.balance_after,
                    tx.reference_number,
                    tx.reason,
                ]
            )
        response = HttpResponse(buf.getvalue(), content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="stock_transactions.csv"'
        return response
