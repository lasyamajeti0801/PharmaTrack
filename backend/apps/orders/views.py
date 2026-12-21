"""API views for pharmacy customers, sales orders, and distribution."""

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

from .models import (
    Distributor,
    OrderReturn,
    PharmacyCustomer,
    ProofOfDelivery,
    SalesOrder,
    Shipment,
)
from .serializers import (
    DeliveryCheckpointSerializer,
    DistributorSerializer,
    OrderReturnSerializer,
    PharmacyCustomerSerializer,
    ProofOfDeliverySerializer,
    SalesOrderSerializer,
    ShipmentSerializer,
    UpdateDeliveryStatusSerializer,
)
from .services import (
    approve_sales_order,
    assign_distributor_to_shipment,
    cancel_sales_order,
    compute_distribution_analytics,
    create_shipment,
    process_order_return,
    record_proof_of_delivery,
    reject_sales_order,
    release_order_reservation,
    reserve_order_stock,
    submit_sales_order,
    update_delivery_status,
)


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


@extend_schema(tags=["Sales Orders"])
class SalesOrderViewSet(viewsets.ModelViewSet):
    """Create and manage B2B pharmaceutical distribution sales orders."""

    queryset = (
        SalesOrder.objects.select_related("customer", "warehouse", "created_by", "approved_by")
        .prefetch_related("items", "items__medicine")
        .all()
    )
    serializer_class = SalesOrderSerializer
    filterset_fields = ["status", "customer", "warehouse"]
    search_fields = ["order_number", "customer__code", "customer__name", "warehouse__code"]
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.PHARMACIST,
            RoleChoices.WAREHOUSE_MANAGER,
            RoleChoices.DISTRIBUTOR,
            RoleChoices.FINANCE_MANAGER,
        )
    ]

    def perform_create(self, serializer: SalesOrderSerializer) -> None:
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=["post"])
    def submit(self, request: Request, pk: str | None = None) -> Response:
        try:
            order = submit_sales_order(self.get_object())
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(order).data,
            message=f"Sales order {order.order_number} submitted.",
        )

    @action(detail=True, methods=["post"])
    def approve(self, request: Request, pk: str | None = None) -> Response:
        try:
            order = approve_sales_order(self.get_object(), approved_by=request.user)
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(order).data,
            message=f"Sales order {order.order_number} approved.",
        )

    @action(detail=True, methods=["post"])
    def reject(self, request: Request, pk: str | None = None) -> Response:
        reason = str(request.data.get("reason", ""))[:255]
        try:
            order = reject_sales_order(self.get_object(), reason=reason)
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(order).data,
            message=f"Sales order {order.order_number} rejected.",
        )

    @action(detail=True, methods=["post"])
    def reserve(self, request: Request, pk: str | None = None) -> Response:
        try:
            order = reserve_order_stock(self.get_object(), performed_by=request.user)
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(order).data,
            message=f"Stock reserved for sales order {order.order_number}.",
        )

    @action(detail=True, methods=["post"])
    def release(self, request: Request, pk: str | None = None) -> Response:
        try:
            order = release_order_reservation(self.get_object(), performed_by=request.user)
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(order).data,
            message=f"Reservation released for sales order {order.order_number}.",
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request: Request, pk: str | None = None) -> Response:
        reason = str(request.data.get("reason", ""))[:255]
        try:
            order = cancel_sales_order(
                self.get_object(), reason=reason, performed_by=request.user
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(order).data,
            message=f"Sales order {order.order_number} cancelled.",
        )

    @action(detail=False, methods=["get"])
    def analytics(self, request: Request) -> Response:
        return success_response(data=compute_distribution_analytics())


@extend_schema(tags=["Shipments"])
class ShipmentViewSet(viewsets.ModelViewSet):
    """Manage outbound pharmaceutical shipments and carrier dispatch."""

    queryset = Shipment.objects.select_related(
        "sales_order", "sales_order__customer", "warehouse", "distributor", "dispatched_by"
    ).all()
    serializer_class = ShipmentSerializer
    filterset_fields = [
        "status",
        "warehouse",
        "distributor",
        "cold_chain_container",
        "sales_order",
    ]
    search_fields = [
        "shipment_number",
        "tracking_number",
        "carrier_name",
        "sales_order__order_number",
    ]
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.WAREHOUSE_MANAGER,
            RoleChoices.DISTRIBUTOR,
            RoleChoices.PHARMACIST,
        )
    ]

    def create(self, request: Request, *args: object, **kwargs: object) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            shipment = create_shipment(
                shipment_number=data["shipment_number"],
                sales_order=data["sales_order"],
                carrier_name=data["carrier_name"],
                distributor=data.get("distributor"),
                tracking_number=data.get("tracking_number", ""),
                estimated_arrival=data.get("estimated_arrival"),
                cold_chain_container=data.get("cold_chain_container"),
                notes=data.get("notes", ""),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return Response(self.get_serializer(shipment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="update-status")
    def update_status(self, request: Request, pk: str | None = None) -> Response:
        shipment = self.get_object()
        serializer = UpdateDeliveryStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            updated = update_delivery_status(
                shipment,
                new_status=data["status"],
                location_name=data["location_name"],
                temperature_celsius=data.get("temperature_celsius"),
                notes=data.get("notes", ""),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(updated).data,
            message=f"Shipment {updated.shipment_number} updated to {updated.status}.",
        )

    @action(detail=True, methods=["get"])
    def tracking(self, request: Request, pk: str | None = None) -> Response:
        shipment = self.get_object()
        checkpoints = shipment.checkpoints.all()
        return success_response(
            data={
                "shipment_number": shipment.shipment_number,
                "status": shipment.status,
                "delivered_at": shipment.delivered_at,
                "checkpoints": DeliveryCheckpointSerializer(checkpoints, many=True).data,
            }
        )

    @action(detail=True, methods=["post"], url_path="assign-distributor")
    def assign_distributor(self, request: Request, pk: str | None = None) -> Response:
        dist_id = request.data.get("distributor")
        distributor = Distributor.objects.filter(pk=dist_id).first()
        if distributor is None:
            return Response(
                {
                    "success": False,
                    "error": {"code": "not_found", "message": "Distributor not found."},
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            updated = assign_distributor_to_shipment(self.get_object(), distributor=distributor)
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=self.get_serializer(updated).data,
            message=f"Distributor {distributor.code} assigned to {updated.shipment_number}.",
        )

    @action(detail=True, methods=["post"], url_path="proof-of-delivery")
    def proof_of_delivery(self, request: Request, pk: str | None = None) -> Response:
        shipment = self.get_object()
        if hasattr(shipment, "proof_of_delivery"):
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "pod_already_recorded",
                        "message": (
                            f"Proof of Delivery already recorded for {shipment.shipment_number}."
                        ),
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )
        payload = {**request.data, "shipment": str(shipment.id)}
        serializer = ProofOfDeliverySerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            pod = record_proof_of_delivery(
                shipment=shipment,
                recipient_name=data["recipient_name"],
                recipient_title=data.get("recipient_title", ""),
                package_intact=data.get("package_intact", True),
                temperature_verified=data.get("temperature_verified", True),
                notes=data.get("notes", ""),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return success_response(
            data=ProofOfDeliverySerializer(pod).data,
            message=f"Proof of Delivery captured for {shipment.shipment_number}.",
            status_code=status.HTTP_201_CREATED,
        )


@extend_schema(tags=["Distributors"])
class DistributorViewSet(viewsets.ModelViewSet):
    """Manage authorized pharmaceutical logistics and cold-chain distributors."""

    queryset = Distributor.objects.all()
    serializer_class = DistributorSerializer
    filterset_fields = ["supports_cold_chain", "is_active"]
    search_fields = ["code", "name", "license_number", "coverage_region"]
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.WAREHOUSE_MANAGER,
            RoleChoices.PHARMACIST,
            RoleChoices.DISTRIBUTOR,
        )
    ]


@extend_schema(tags=["Order Returns"])
class OrderReturnViewSet(viewsets.ModelViewSet):
    """Process customer pharmaceutical returns and route intact vs damaged stock."""

    queryset = OrderReturn.objects.select_related(
        "sales_order", "batch", "inspected_by"
    ).all()
    serializer_class = OrderReturnSerializer
    filterset_fields = ["condition", "status", "restocked", "sales_order"]
    search_fields = ["return_number", "sales_order__order_number", "batch__batch_number"]
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.WAREHOUSE_MANAGER,
            RoleChoices.QC_OFFICER,
            RoleChoices.PHARMACIST,
        )
    ]

    def create(self, request: Request, *args: object, **kwargs: object) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            ret = process_order_return(
                return_number=data["return_number"],
                sales_order=data["sales_order"],
                batch=data["batch"],
                quantity_returned=data["quantity_returned"],
                condition=data.get("condition", "intact"),
                reason=data["reason"],
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return Response(self.get_serializer(ret).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["Proof of Delivery"])
class ProofOfDeliveryViewSet(viewsets.ModelViewSet):
    """Capture and inspect verified delivery receipts for outbound shipments."""

    queryset = ProofOfDelivery.objects.select_related(
        "shipment", "shipment__sales_order", "recorded_by"
    ).all()
    serializer_class = ProofOfDeliverySerializer
    filterset_fields = ["package_intact", "temperature_verified", "shipment"]
    search_fields = ["shipment__shipment_number", "recipient_name", "signature_hash"]
    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.DISTRIBUTOR,
            RoleChoices.WAREHOUSE_MANAGER,
            RoleChoices.PHARMACIST,
        )
    ]

    def create(self, request: Request, *args: object, **kwargs: object) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            pod = record_proof_of_delivery(
                shipment=data["shipment"],
                recipient_name=data["recipient_name"],
                recipient_title=data.get("recipient_title", ""),
                package_intact=data.get("package_intact", True),
                temperature_verified=data.get("temperature_verified", True),
                notes=data.get("notes", ""),
                performed_by=request.user,
            )
        except StockOperationError as exc:
            return Response(
                {"success": False, "error": {"code": exc.code, "message": exc.message}},
                status=exc.status_code,
            )
        return Response(self.get_serializer(pod).data, status=status.HTTP_201_CREATED)
