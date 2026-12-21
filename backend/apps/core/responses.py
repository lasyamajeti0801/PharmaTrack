"""Standardized API response builders."""

from __future__ import annotations

from typing import Any

from rest_framework import status
from rest_framework.response import Response


def success_response(
    data: Any = None,
    message: str = "OK",
    status_code: int = status.HTTP_200_OK,
) -> Response:
    """Return a consistent JSON envelope for non-list action responses."""
    return Response(
        {
            "success": True,
            "message": message,
            "data": data,
        },
        status=status_code,
    )
