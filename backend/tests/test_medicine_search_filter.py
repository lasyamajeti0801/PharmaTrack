"""Tests for multi-criteria medicine search and filtering."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.products.models import (
    DosageForm,
    Manufacturer,
    Medicine,
    MedicineCategory,
    StorageCondition,
)

User = get_user_model()


@pytest.mark.django_db
def test_medicine_search_and_filter_combinations() -> None:
    """Verify full-text search, category_code, cold_chain, and price range filters."""
    user = User.objects.create_user(
        email="pharm@pharmatrack.io", password="Pw123456!", role=RoleChoices.PHARMACIST
    )
    cat_bio = MedicineCategory.objects.create(name="Biologics", code="BIO")
    cat_abx = MedicineCategory.objects.create(name="Antibiotics", code="ABX")
    mfg = Manufacturer.objects.create(name="Apex", code="APX", country="India")
    dosage = DosageForm.objects.create(name="Vial", code="VIL", route_of_administration="IV")

    Medicine.objects.create(
        sku="SKU-BIO-01",
        generic_name="Insulin Aspart",
        brand_name="NovoCare",
        category=cat_bio,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="100 U/mL",
        unit_price=Decimal("42.00"),
        storage_condition=StorageCondition.REFRIGERATED,
    )
    Medicine.objects.create(
        sku="SKU-ABX-01",
        generic_name="Amoxicillin",
        brand_name="AmoxilPro",
        category=cat_abx,
        manufacturer=mfg,
        dosage_form=dosage,
        strength="500 mg",
        unit_price=Decimal("8.50"),
        storage_condition=StorageCondition.AMBIENT,
    )

    client = APIClient()
    client.force_authenticate(user=user)
    url = reverse("products:medicine-list")

    search_res = client.get(url, {"search": "Amoxicillin"})
    assert search_res.status_code == status.HTTP_200_OK
    assert search_res.json()["count"] == 1
    assert search_res.json()["results"][0]["sku"] == "SKU-ABX-01"

    cold_res = client.get(url, {"cold_chain_required": "true", "min_price": "20"})
    assert cold_res.status_code == status.HTTP_200_OK
    assert cold_res.json()["count"] == 1
    assert cold_res.json()["results"][0]["sku"] == "SKU-BIO-01"

    cat_res = client.get(url, {"category_code": "abx"})
    assert cat_res.status_code == status.HTTP_200_OK
    assert cat_res.json()["count"] == 1
