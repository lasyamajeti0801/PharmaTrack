"""API views for AI demand forecasting, anomalies, inventory risks, and cold-chain alerts."""

from __future__ import annotations

from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import RoleChoices
from apps.accounts.permissions import roles_or_auditor_readonly
from apps.core.responses import success_response

from .services import run_preprocessing_summary


@extend_schema(tags=["AI & Analytics"])
class AnalyticsViewSet(viewsets.ViewSet):
    """Pharmaceutical demand preprocessing, forecasting, and risk detection APIs."""

    permission_classes = [
        roles_or_auditor_readonly(
            RoleChoices.PHARMACIST,
            RoleChoices.WAREHOUSE_MANAGER,
            RoleChoices.FINANCE_MANAGER,
            RoleChoices.QC_OFFICER,
        )
    ]

    @action(detail=False, methods=["get"])
    def preprocess(self, request: Request) -> Response:
        return success_response(data=run_preprocessing_summary())
