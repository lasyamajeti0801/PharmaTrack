"""API views for billing, invoices, taxes, discounts, payments, and financial reports."""

from __future__ import annotations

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
from apps.procurement.serializers import SupplierPaymentSerializer

from .models import DiscountRule, Invoice, PaymentTransaction, TaxRule
from .pdf import render_invoice_pdf
from .serializers import (
    DiscountRuleSerializer,
    GenerateInvoiceFromOrderSerializer,
    InvoiceSerializer,
    PaymentTransactionSerializer,
    TaxRuleSerializer,
)
from .services import (
    apply_discount_to_invoice,
    apply_tax_to_invoice,
    compute_accounts_receivable_aging,
    compute_revenue_analytics,
    compute_supplier_payables,
    flag_overdue_invoices,
    generate_invoice_from_order,
    record_invoice_payment,
    settle_supplier_payable,
    void_invoice,
)


@extend_schema(tags=["Invoices"])
class InvoiceViewSet(viewsets.ModelViewSet):
    """Generate, inspect, and manage customer billing invoices."""

    queryset = (
        Invoice.objects.select_related("customer", "sales_order", "tax_rule", "discount_rule")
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
                tax_rule=data.get("tax_rule"),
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

    @action(detail=True, methods=["post"], url_path="apply-tax")
    def apply_tax(self, request: Request, pk: str | None = None) -> Response:
        tax_rule_id = request.data.get("tax_rule")
        tax_rule = TaxRule.objects.filter(pk=tax_rule_id).first()
        if tax_rule is None:
            return Response(
                {
                    "success": False,
                    "error": {"code": "not_found", "message": "Tax rule not found."},
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            invoice = apply_tax_to_invoice(self.get_object(), tax_rule=tax_rule)
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(invoice).data,
            message=f"Tax rule {tax_rule.code} applied to {invoice.invoice_number}.",
        )

    @action(detail=True, methods=["post"], url_path="apply-discount")
    def apply_discount(self, request: Request, pk: str | None = None) -> Response:
        disc_id = request.data.get("discount_rule")
        discount_rule = DiscountRule.objects.filter(pk=disc_id).first()
        if discount_rule is None:
            return Response(
                {
                    "success": False,
                    "error": {"code": "not_found", "message": "Discount rule not found."},
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            invoice = apply_discount_to_invoice(self.get_object(), discount_rule=discount_rule)
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(invoice).data,
            message=f"Discount {discount_rule.code} applied to {invoice.invoice_number}.",
        )

    @action(detail=True, methods=["post"], url_path="record-payment")
    def record_payment(self, request: Request, pk: str | None = None) -> Response:
        invoice = self.get_object()
        payload = {**request.data, "invoice": str(invoice.id)}
        serializer = PaymentTransactionSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            txn = record_invoice_payment(
                transaction_reference=data["transaction_reference"],
                invoice=invoice,
                amount=data["amount"],
                payment_method=data.get("payment_method", "ach"),
                notes=data.get("notes", ""),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=PaymentTransactionSerializer(txn).data,
            message=f"Payment {txn.transaction_reference} recorded.",
            status_code=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["get"])
    def receivables(self, request: Request) -> Response:
        return success_response(data=compute_accounts_receivable_aging())

    @action(detail=False, methods=["post"], url_path="flag-overdue")
    def flag_overdue(self, request: Request) -> Response:
        return success_response(
            data=flag_overdue_invoices(),
            message="Overdue receivables check completed.",
        )

    @action(detail=True, methods=["get"], url_path="download-pdf")
    def download_pdf(self, request: Request, pk: str | None = None) -> HttpResponse:
        invoice = self.get_object()
        pdf_bytes = render_invoice_pdf(invoice)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{invoice.invoice_number}.pdf"'
        return response

    @action(detail=False, methods=["get"], url_path="revenue-analytics")
    def revenue_analytics(self, request: Request) -> Response:
        return success_response(data=compute_revenue_analytics())


@extend_schema(tags=["Tax Rules"])
class TaxRuleViewSet(viewsets.ModelViewSet):
    """Manage configurable regional tax percentages for invoicing."""

    queryset = TaxRule.objects.all()
    serializer_class = TaxRuleSerializer
    filterset_fields = ["is_active", "region"]
    search_fields = ["code", "name", "region"]
    permission_classes = [roles_or_auditor_readonly(RoleChoices.FINANCE_MANAGER)]


@extend_schema(tags=["Discounts"])
class DiscountRuleViewSet(viewsets.ModelViewSet):
    """Manage promotional and volume discount rules for pharmacy billing."""

    queryset = DiscountRule.objects.all()
    serializer_class = DiscountRuleSerializer
    filterset_fields = ["discount_type", "is_active"]
    search_fields = ["code", "name"]
    permission_classes = [roles_or_auditor_readonly(RoleChoices.FINANCE_MANAGER)]


@extend_schema(tags=["Payments"])
class PaymentTransactionViewSet(viewsets.ModelViewSet):
    """Record and reconcile incoming customer invoice payments."""

    queryset = PaymentTransaction.objects.select_related(
        "invoice", "customer", "recorded_by"
    ).all()
    serializer_class = PaymentTransactionSerializer
    filterset_fields = ["invoice", "customer", "payment_method", "status"]
    search_fields = ["transaction_reference", "invoice__invoice_number", "customer__code"]
    permission_classes = [roles_or_auditor_readonly(RoleChoices.FINANCE_MANAGER)]

    def create(self, request: Request, *args: object, **kwargs: object) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            txn = record_invoice_payment(
                transaction_reference=data["transaction_reference"],
                invoice=data["invoice"],
                amount=data["amount"],
                payment_method=data.get("payment_method", "ach"),
                notes=data.get("notes", ""),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return Response(self.get_serializer(txn).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["Supplier Payables"])
class SupplierPayableViewSet(viewsets.ViewSet):
    """Inspect open supplier liabilities and settle Purchase Order payables."""

    permission_classes = [roles_or_auditor_readonly(RoleChoices.FINANCE_MANAGER)]

    def list(self, request: Request) -> Response:
        return success_response(data=compute_supplier_payables())

    @action(detail=False, methods=["post"])
    def settle(self, request: Request) -> Response:
        serializer = SupplierPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            payment = settle_supplier_payable(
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
        return success_response(
            data=SupplierPaymentSerializer(payment).data,
            message=f"Payable settled with reference {payment.payment_reference}.",
            status_code=status.HTTP_201_CREATED,
        )
