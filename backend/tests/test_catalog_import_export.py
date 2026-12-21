"""Tests for medicine catalog CSV export and bulk import."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_catalog_csv_export_and_import_roundtrip() -> None:
    """Verify CSV export and import create/update SKUs and capture invalid rows."""
    pharmacist = User.objects.create_user(
        email="pharm@pharmatrack.io", password="Pw123456!", role=RoleChoices.PHARMACIST
    )
    cat = MedicineCategory.objects.create(name="Antibiotics", code="ABX")
    mfg = Manufacturer.objects.create(name="Apex", code="APX", country="India")
    dosage = DosageForm.objects.create(name="Tablet", code="TAB", route_of_administration="Oral")
    Medicine.objects.create(
        sku="SKU-EX-1",
        generic_name="Amoxicillin",
        brand_name="Amoxil",
        category=cat,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="500 mg",
        unit_price=Decimal("5.00"),
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)

    export_res = client.get(reverse("products:medicine-export-csv"))
    assert export_res.status_code == status.HTTP_200_OK
    assert export_res["Content-Type"].startswith("text/csv")
    csv_body = export_res.content.decode("utf-8")
    assert "SKU-EX-1" in csv_body

    import_payload = (
        "sku,brand_name,generic_name,category_code,manufacturer_code,dosage_form_code,"
        "strength,unit_price,reorder_level,storage_condition,is_active\n"
        "SKU-EX-1,AmoxilUpdated,Amoxicillin,ABX,APX,TAB,500 mg,6.50,40,ambient,true\n"
        "SKU-NEW-2,CefiximeCare,Cefixime,ABX,APX,TAB,200 mg,11.20,60,ambient,true\n"
        "SKU-BAD-3,BadMed,Unknown,NOPE,APX,TAB,100 mg,5.00,10,ambient,true\n"
    )
    upload = SimpleUploadedFile(
        "medicines.csv", import_payload.encode("utf-8"), content_type="text/csv"
    )
    import_res = client.post(reverse("products:medicine-import-csv"), {"file": upload})
    assert import_res.status_code == status.HTTP_200_OK
    summary = import_res.json()["data"]
    assert summary["updated"] == 1
    assert summary["created"] == 1
    assert len(summary["errors"]) == 1
    assert Medicine.objects.get(sku="SKU-EX-1").brand_name == "AmoxilUpdated"
    assert Medicine.objects.filter(sku="SKU-NEW-2").exists()
