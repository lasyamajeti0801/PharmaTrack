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

from .services import (
    get_overstock_risks,
    get_reorder_recommendations,
    get_shortage_predictions,
    run_baseline_forecast,
    run_forecast_evaluation,
    run_preprocessing_summary,
    run_xgboost_forecast,
    scan_inventory_anomalies,
)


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

    @action(detail=False, methods=["get"], url_path="baseline-forecast")
    def baseline_forecast(self, request: Request) -> Response:
        sku = request.query_params.get("sku") or None
        try:
            horizon = max(7, min(int(request.query_params.get("horizon_days", "30")), 90))
        except ValueError:
            horizon = 30
        try:
            result = run_baseline_forecast(sku=sku, horizon_days=horizon)
        except ValueError as exc:
            return Response(
                {"success": False, "error": {"code": "unknown_sku", "message": str(exc)}},
                status=404,
            )
        return success_response(data=result)

    @action(detail=False, methods=["get"], url_path="xgboost-forecast")
    def xgboost_forecast(self, request: Request) -> Response:
        sku = request.query_params.get("sku") or None
        try:
            horizon = max(7, min(int(request.query_params.get("horizon_days", "30")), 90))
        except ValueError:
            horizon = 30
        try:
            result = run_xgboost_forecast(sku=sku, horizon_days=horizon)
        except ValueError as exc:
            return Response(
                {"success": False, "error": {"code": "unknown_sku", "message": str(exc)}},
                status=404,
            )
        return success_response(data=result)

    @action(detail=False, methods=["get"])
    def evaluation(self, request: Request) -> Response:
        sku = request.query_params.get("sku") or None
        try:
            result = run_forecast_evaluation(sku=sku)
        except ValueError as exc:
            return Response(
                {"success": False, "error": {"code": "unknown_sku", "message": str(exc)}},
                status=404,
            )
        return success_response(data=result)

    @action(detail=False, methods=["get"], url_path="reorder-recommendations")
    def reorder_recommendations(self, request: Request) -> Response:
        try:
            horizon = max(7, min(int(request.query_params.get("horizon_days", "30")), 90))
        except ValueError:
            horizon = 30
        return success_response(data=get_reorder_recommendations(horizon_days=horizon))

    @action(detail=False, methods=["get"], url_path="shortage-risk")
    def shortage_risk(self, request: Request) -> Response:
        try:
            horizon = max(7, min(int(request.query_params.get("horizon_days", "30")), 90))
        except ValueError:
            horizon = 30
        return success_response(data=get_shortage_predictions(horizon_days=horizon))

    @action(detail=False, methods=["get"], url_path="overstock-risk")
    def overstock_risk(self, request: Request) -> Response:
        try:
            max_cover = max(30, min(int(request.query_params.get("max_cover_days", "90")), 365))
        except ValueError:
            max_cover = 90
        return success_response(data=get_overstock_risks(max_cover_days=max_cover))

    @action(detail=False, methods=["get"])
    def anomalies(self, request: Request) -> Response:
        return success_response(data=scan_inventory_anomalies())
