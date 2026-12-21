"""Tests for Code128 barcode and QR code generation endpoints."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_assign_and_render_barcode_and_qrcode() -> None:
    """Verify barcode assignment, Code128 SVG, and QR PNG generation."""
    pharmacist = User.objects.create_user(
        email="pharm@pharmatrack.io", password="Pw123456!", role=RoleChoices.PHARMACIST
    )
    cat = MedicineCategory.objects.create(name="Cardiology", code="CRD")
    mfg = Manufacturer.objects.create(name="CardioLabs", code="CLB", country="Switzerland")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    med = Medicine.objects.create(
        sku="SKU-ATN-50",
        generic_name="Atenolol",
        brand_name="TenorminCare",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="50 mg",
        unit_price=Decimal("6.75"),
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)

    assign_res = client.post(reverse("products:medicine-assign-barcode", args=[med.id]))
    assert assign_res.status_code == status.HTTP_200_OK
    assert assign_res.json()["data"]["barcode"] == "PT-SKU-ATN-50"

    svg_res = client.get(reverse("products:medicine-barcode", args=[med.id]))
    assert svg_res.status_code == status.HTTP_200_OK
    assert svg_res["Content-Type"] == "image/svg+xml"
    assert b"<svg" in svg_res.content

    qr_res = client.get(reverse("products:medicine-qrcode", args=[med.id]))
    assert qr_res.status_code == status.HTTP_200_OK
    assert qr_res["Content-Type"] == "image/png"
    assert qr_res.content.startswith(b"\x89PNG")
