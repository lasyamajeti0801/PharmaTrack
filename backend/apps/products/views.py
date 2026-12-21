"""API views for pharmaceutical products and catalog management."""

from __future__ import annotations

from django.db.models import Count, ProtectedError
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import RoleChoices
from apps.accounts.permissions import roles_or_auditor_readonly
from apps.core.responses import success_response

from .filters import MedicineFilter
from .models import DosageForm, Manufacturer, Medicine, MedicineCategory
from .serializers import (
    DosageFormSerializer,
    ManufacturerSerializer,
    MedicineCategorySerializer,
    MedicineSerializer,
)


@extend_schema(tags=["Medicine Categories"])
class MedicineCategoryViewSet(viewsets.ModelViewSet):
    """Manage therapeutic and operational medicine categories."""

    serializer_class = MedicineCategorySerializer
    filterset_fields = ["is_active"]
    search_fields = ["name", "code", "description"]
    ordering_fields = ["name", "code", "created_at"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [
                roles_or_auditor_readonly(
                    RoleChoices.PHARMACIST,
                    RoleChoices.WAREHOUSE_MANAGER,
                    RoleChoices.SUPPLIER,
                    RoleChoices.QC_OFFICER,
                )()
            ]
        return [
            roles_or_auditor_readonly(
                RoleChoices.PHARMACIST,
                RoleChoices.WAREHOUSE_MANAGER,
            )()
        ]

    def get_queryset(self):
        return MedicineCategory.objects.annotate(medicine_count=Count("medicines")).order_by(
            "name"
        )

    def destroy(self, request: Request, *args: object, **kwargs: object) -> Response:
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "category_in_use",
                        "message": "Cannot delete a category that is referenced by medicines.",
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )


@extend_schema(tags=["Medicines"])
class MedicineViewSet(viewsets.ModelViewSet):
    """CRUD and deactivation endpoints for pharmaceutical medicines."""

    queryset = (
        Medicine.objects.select_related("category", "manufacturer", "dosage_form")
        .all()
        .order_by("brand_name", "generic_name")
    )
    serializer_class = MedicineSerializer
    filterset_class = MedicineFilter
    search_fields = [
        "sku",
        "ndc_code",
        "barcode",
        "generic_name",
        "brand_name",
        "strength",
        "category__name",
        "manufacturer__name",
    ]
    ordering_fields = ["brand_name", "generic_name", "unit_price", "created_at"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [
                roles_or_auditor_readonly(
                    RoleChoices.PHARMACIST,
                    RoleChoices.WAREHOUSE_MANAGER,
                    RoleChoices.SUPPLIER,
                    RoleChoices.QC_OFFICER,
                )()
            ]
        return [
            roles_or_auditor_readonly(
                RoleChoices.PHARMACIST,
                RoleChoices.WAREHOUSE_MANAGER,
            )()
        ]

    @action(detail=True, methods=["post"])
    def deactivate(self, request: Request, pk: str | None = None) -> Response:
        medicine = self.get_object()
        medicine.is_active = False
        medicine.save(update_fields=["is_active", "updated_at"])
        return success_response(
            data=MedicineSerializer(medicine).data,
            message="Medicine deactivated.",
        )


@extend_schema(tags=["Manufacturers"])
class ManufacturerViewSet(viewsets.ModelViewSet):
    """Manage licensed pharmaceutical manufacturers and GMP metadata."""

    serializer_class = ManufacturerSerializer
    filterset_fields = ["country", "is_active"]
    search_fields = ["name", "code", "country", "gmp_certificate_number"]
    ordering_fields = ["name", "code", "country", "created_at"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [
                roles_or_auditor_readonly(
                    RoleChoices.PHARMACIST,
                    RoleChoices.WAREHOUSE_MANAGER,
                    RoleChoices.SUPPLIER,
                    RoleChoices.QC_OFFICER,
                )()
            ]
        return [
            roles_or_auditor_readonly(
                RoleChoices.PHARMACIST,
                RoleChoices.WAREHOUSE_MANAGER,
                RoleChoices.QC_OFFICER,
            )()
        ]

    def get_queryset(self):
        return Manufacturer.objects.annotate(medicine_count=Count("medicines")).order_by("name")

    def destroy(self, request: Request, *args: object, **kwargs: object) -> Response:
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "manufacturer_in_use",
                        "message": "Cannot delete manufacturer referenced by existing medicines.",
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )


@extend_schema(tags=["Dosage Forms"])
class DosageFormViewSet(viewsets.ModelViewSet):
    """Manage pharmaceutical dosage forms and routes of administration."""

    serializer_class = DosageFormSerializer
    filterset_fields = ["route_of_administration", "unit_of_measure"]
    search_fields = ["name", "code", "route_of_administration"]
    ordering_fields = ["name", "code", "created_at"]

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [
                roles_or_auditor_readonly(
                    RoleChoices.PHARMACIST,
                    RoleChoices.WAREHOUSE_MANAGER,
                    RoleChoices.SUPPLIER,
                    RoleChoices.QC_OFFICER,
                )()
            ]
        return [
            roles_or_auditor_readonly(
                RoleChoices.PHARMACIST,
                RoleChoices.WAREHOUSE_MANAGER,
            )()
        ]

    def get_queryset(self):
        return DosageForm.objects.annotate(medicine_count=Count("medicines")).order_by("name")

    def destroy(self, request: Request, *args: object, **kwargs: object) -> Response:
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {
                    "success": False,
                    "error": {
                        "code": "dosage_form_in_use",
                        "message": "Cannot delete dosage form referenced by existing medicines.",
                    },
                },
                status=status.HTTP_409_CONFLICT,
            )
