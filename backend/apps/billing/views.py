"""API views for billing, invoices, taxes, discounts, payments, and financial reports."""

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
from apps.inventory.services import StockOperationError

from .models import Invoice
from .serializers import GenerateInvoiceFromOrderSerializer, InvoiceSerializer
from .services import generate_invoice_from_order, void_invoice


@extend_schema(tags=["Invoices"])
class InvoiceViewSet(viewsets.ModelViewSet):
    """Generate, inspect, and manage customer billing invoices."""

    queryset = (
        Invoice.objects.select_related("customer", "sales_order")
        .prefetch_related("items", "items__medicine")
        .all()
    )
    serializer_class = InvoiceSerializer
    filterset_fields = ["status", "customer", "currency"]
    search_fields = [
        "invoice_number",
        "customer__code",
        "customer__name",
        "sales_order__order_number",
    ]
    ordering_fields = ["issue_date", "due_date", "total_amount", "created_at"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [
                roles_or_auditor_readonly(
                    RoleChoices.FINANCE_MANAGER,
                    RoleChoices.PHARMACIST,
                    RoleChoices.DISTRIBUTOR,
                )()
            ]
        return [
            roles_or_auditor_readonly(
                RoleChoices.FINANCE_MANAGER,
                RoleChoices.PHARMACIST,
            )()
        ]

    @action(detail=False, methods=["post"], url_path="from-order")
    def from_order(self, request: Request) -> Response:
        serializer = GenerateInvoiceFromOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            invoice = generate_invoice_from_order(
                sales_order=data["sales_order"],
                invoice_number=data.get("invoice_number") or None,
                due_date=data.get("due_date"),
                notes=data.get("notes", ""),
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return Response(self.get_serializer(invoice).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def void(self, request: Request, pk: str | None = None) -> Response:
        reason = str(request.data.get("reason", ""))[:255]
        try:
            invoice = void_invoice(self.get_object(), reason=reason)
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(invoice).data,
            message=f"Invoice {invoice.invoice_number} voided.",
        )
