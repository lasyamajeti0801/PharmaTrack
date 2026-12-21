"""Tests for password reset request and confirmation workflows."""

import re

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

User = get_user_model()


@pytest.mark.django_db
def test_password_reset_full_flow() -> None:
    """Verify password reset request dispatches token and confirm updates password."""
    user = User.objects.create_user(
        email="reset.user@pharmatrack.io",
        password="OldPassword#2026",
        first_name="Liam",
        last_name="Cole",
        is_active=True,
    )
    client = APIClient()

    req_res = client.post(
        reverse("accounts:password-reset"),
        {"email": user.email},
        format="json",
    )
    assert req_res.status_code == status.HTTP_200_OK
    assert len(mail.outbox) == 1

    match = re.search(r"uid=([^\s]+)\s+and\s+token=([^\s.]+)", mail.outbox[0].body)
    assert match is not None
    uid, token = match.group(1), match.group(2)

    confirm_res = client.post(
        reverse("accounts:password-reset-confirm"),
        {
            "uid": uid,
            "token": token,
            "new_password": "NewStrongPassword#99",
            "new_password_confirm": "NewStrongPassword#99",
        },
        format="json",
    )
    assert confirm_res.status_code == status.HTTP_200_OK

    # Old token cannot be reused
    reuse_res = client.post(
        reverse("accounts:password-reset-confirm"),
        {
            "uid": uid,
            "token": token,
            "new_password": "AnotherPassword#99",
            "new_password_confirm": "AnotherPassword#99",
        },
        format="json",
    )
    assert reuse_res.status_code == status.HTTP_400_BAD_REQUEST

    # Login with new password succeeds
    login_res = client.post(
        reverse("accounts:login"),
        {"email": user.email, "password": "NewStrongPassword#99"},
        format="json",
    )
    assert login_res.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_password_reset_unknown_email_does_not_leak_existence() -> None:
    """Verify unknown emails return generic 200 without sending email."""
    client = APIClient()
    res = client.post(
        reverse("accounts:password-reset"),
        {"email": "nonexistent@pharmatrack.io"},
        format="json",
    )
    assert res.status_code == status.HTTP_200_OK
    assert len(mail.outbox) == 0
