"""Tests for centralized REST API architecture, OpenAPI schema, and error handling."""

import pytest
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.urls import reverse
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.test import APIClient, APIRequestFactory

from apps.core.exceptions import pharmatrack_exception_handler
from apps.core.pagination import StandardResultsSetPagination
from apps.core.responses import success_response


@pytest.mark.django_db
def test_api_root_and_openapi_schema() -> None:
    """Verify API v1 discovery and OpenAPI schema generation."""
    client = APIClient()

    root_res = client.get(reverse("core:api-root"))
    assert root_res.status_code == status.HTTP_200_OK
    assert root_res.json()["version"] == "1.0.0"

    schema_res = client.get(reverse("api-schema"))
    assert schema_res.status_code == status.HTTP_200_OK
    assert "openapi" in schema_res.content.decode("utf-8")


def test_exception_handler_standard_envelope() -> None:
    """Verify DRF and Django errors normalize into consistent JSON error envelopes."""
    drf_res = pharmatrack_exception_handler(ValidationError({"name": ["Required."]}), {})
    assert drf_res is not None
    assert drf_res.status_code == status.HTTP_400_BAD_REQUEST
    assert drf_res.data["success"] is False
    assert drf_res.data["error"]["code"] == "invalid"

    not_found_res = pharmatrack_exception_handler(NotFound("Missing item"), {})
    assert not_found_res is not None
    assert not_found_res.status_code == status.HTTP_404_NOT_FOUND
    assert not_found_res.data["error"]["code"] == "not_found"

    django_val_res = pharmatrack_exception_handler(DjangoValidationError("Bad value"), {})
    assert django_val_res is not None
    assert django_val_res.status_code == status.HTTP_400_BAD_REQUEST
    assert django_val_res.data["error"]["code"] == "validation_error"

    integrity_res = pharmatrack_exception_handler(IntegrityError("duplicate key"), {})
    assert integrity_res is not None
    assert integrity_res.status_code == status.HTTP_409_CONFLICT
    assert integrity_res.data["error"]["code"] == "integrity_error"


def test_pagination_and_success_response_helpers() -> None:
    """Verify StandardResultsSetPagination metadata and success_response envelope."""
    factory = APIRequestFactory()
    request = factory.get("/api/v1/items/?page=2&page_size=5")

    paginator = StandardResultsSetPagination()
    from rest_framework.request import Request

    drf_request = Request(request)
    items = list(range(12))
    page = paginator.paginate_queryset(items, drf_request)
    assert page == [5, 6, 7, 8, 9]

    paginated = paginator.get_paginated_response(page)
    assert paginated.data["count"] == 12
    assert paginated.data["total_pages"] == 3
    assert paginated.data["current_page"] == 2

    res = success_response({"id": 1}, message="Created", status_code=status.HTTP_201_CREATED)
    assert res.status_code == status.HTTP_201_CREATED
    assert res.data == {"success": True, "message": "Created", "data": {"id": 1}}
