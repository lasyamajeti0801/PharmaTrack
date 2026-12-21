"""Core health check and system metadata views."""

from django.db import connections
from django.db.utils import OperationalError
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .responses import success_response
from .search import execute_global_search


class APIRootView(APIView):
    """Discovery endpoint for PharmaTrack API v1."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(summary="API Root", description="Return API metadata and documentation links.")
    def get(self, request: Request) -> Response:
        """Return API service metadata and key links."""
        return Response(
            {
                "name": "PharmaTrack REST API",
                "version": "1.0.0",
                "endpoints": {
                    "health": request.build_absolute_uri("health/"),
                    "schema": request.build_absolute_uri("schema/"),
                    "docs": request.build_absolute_uri("docs/"),
                    "redoc": request.build_absolute_uri("redoc/"),
                },
            }
        )


class HealthCheckView(APIView):
    """Service health check verifying Django and database connectivity."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request: Request) -> Response:
        """Return service status and database health."""
        db_status = "ok"
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except OperationalError:
            db_status = "error"

        http_status = (
            status.HTTP_200_OK if db_status == "ok" else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        return Response(
            {
                "status": "healthy" if db_status == "ok" else "degraded",
                "service": "pharmatrack-backend",
                "database": db_status,
            },
            status=http_status,
        )


class GlobalSearchView(APIView):
    """Role-aware search across medicines, batches, warehouses, suppliers, orders, and billing."""

    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Global Search", tags=["System"])
    def get(self, request: Request) -> Response:
        query = request.query_params.get("q", "")
        try:
            limit = max(1, min(int(request.query_params.get("limit", "5")), 20))
        except ValueError:
            limit = 5
        return success_response(data=execute_global_search(request.user, query=query, limit=limit))
