"""Tests for barcode and QR code scanning lookup APIs."""

import json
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
def test_scan_by_barcode_sku_and_qr_json() -> None:
    """Verify /medicines/scan/ resolves barcodes, SKUs, and QR JSON payloads."""
    user = User.objects.create_user(
        email="wh@pharmatrack.io", password="Pw123456!", role=RoleChoices.WAREHOUSE_MANAGER
    )
    cat = MedicineCategory.objects.create(name="Antibiotics", code="ABX")
    mfg = Manufacturer.objects.create(name="Apex", code="APX", country="India")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    med = Medicine.objects.create(
        sku="SKU-AZI-500",
        barcode="PT-SKU-AZI-500",
        ndc_code="0093-7146-18",
        generic_name="Azithromycin",
        brand_name="AzithroCare",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="500 mg",
        unit_price=Decimal("12.00"),
    )

    client = APIClient()
    client.force_authenticate(user=user)
    scan_url = reverse("products:medicine-scan")

    by_barcode = client.get(scan_url, {"code": "PT-SKU-AZI-500"})
    assert by_barcode.status_code == status.HTTP_200_OK
    assert by_barcode.json()["data"]["sku"] == "SKU-AZI-500"

    qr_payload = json.dumps({"type": "pharmatrack_medicine", "id": str(med.id), "sku": med.sku})
    by_qr = client.get(scan_url, {"code": qr_payload})
    assert by_qr.status_code == status.HTTP_200_OK
    assert by_qr.json()["data"]["id"] == str(med.id)

    missing = client.get(scan_url, {"code": "UNKNOWN-999"})
    assert missing.status_code == status.HTTP_404_NOT_FOUND
