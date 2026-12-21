"""Centralized exception handling for PharmaTrack REST APIs."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler


def _extract_message(detail: Any) -> str:
    if isinstance(detail, dict):
        if "detail" in detail:
            return str(detail["detail"])
        first_key = next(iter(detail), None)
        if first_key is not None:
            return f"{first_key}: {_extract_message(detail[first_key])}"
    if isinstance(detail, list) and detail:
        return _extract_message(detail[0])
    return str(detail)


def pharmatrack_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Wrap DRF and Django validation/integrity exceptions in a standard error envelope."""
    if isinstance(exc, DjangoValidationError):
        detail = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
        return Response(
            {
                "success": False,
                "error": {
                    "code": "validation_error",
                    "message": _extract_message(detail),
                    "details": detail,
                },
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if isinstance(exc, IntegrityError):
        return Response(
            {
                "success": False,
                "error": {
                    "code": "integrity_error",
                    "message": "Database integrity constraint violated.",
                    "details": None,
                },
            },
            status=status.HTTP_409_CONFLICT,
        )

    response = exception_handler(exc, context)
    if response is None:
        return None

    code = "api_error"
    if isinstance(exc, APIException):
        code = getattr(exc, "default_code", "api_error")
    elif isinstance(exc, Http404):
        code = "not_found"

    payload = {
        "success": False,
        "error": {
            "code": str(code),
            "message": _extract_message(response.data),
            "details": response.data,
        },
    }
    response.data = payload
    return response
