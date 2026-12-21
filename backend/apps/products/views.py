"""API views for pharmaceutical products and catalog management."""

from __future__ import annotations

from django.db.models import Count, ProtectedError
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.permissions import SAFE_METHODS
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import RoleChoices
from apps.accounts.permissions import roles_or_auditor_readonly

from .models import MedicineCategory
from .serializers import MedicineCategorySerializer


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
