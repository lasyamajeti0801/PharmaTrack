"""Tests for medicine CRUD APIs, validation, deactivation, and RBAC."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.products.models import DosageForm, Manufacturer, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_medicine_crud_lifecycle_and_validation() -> None:
    """Verify full medicine CRUD, deactivation, and invalid temp validation."""
    pharmacist = User.objects.create_user(
        email="pharm@pharmatrack.io", password="Pw123456!", role=RoleChoices.PHARMACIST
    )
    cat = MedicineCategory.objects.create(name="Antivirals", code="ATV")
    mfg = Manufacturer.objects.create(name="BioNova", code="BNV", country="Germany")
    dosage = DosageForm.objects.create(
        name="Capsule", code="CAP", route_of_administration="Oral"
    )

    client = APIClient()
    client.force_authenticate(user=pharmacist)

    create_res = client.post(
        reverse("products:medicine-list"),
        {
            "sku": "sku-osel-75",
            "generic_name": "Oseltamivir",
            "brand_name": "TamifluCare",
            "category": str(cat.id),
            "manufacturer": str(mfg.id),
            "dosage_form": str(dosage.id),
            "strength": "75 mg",
            "pack_size": 10,
            "unit_price": "18.50",
            "reorder_level": 40,
            "storage_condition": "ambient",
        },
        format="json",
    )
    assert create_res.status_code == status.HTTP_201_CREATED
    body = create_res.json()
    assert body["sku"] == "SKU-OSEL-75"
    assert body["category_name"] == "Antivirals"
    med_id = body["id"]

    # Update price
    patch_res = client.patch(
        reverse("products:medicine-detail", args=[med_id]),
        {"unit_price": "19.25"},
        format="json",
    )
    assert patch_res.status_code == status.HTTP_200_OK
    assert patch_res.json()["unit_price"] == "19.25"

    # Reject invalid temperature bounds
    bad_temp = client.patch(
        reverse("products:medicine-detail", args=[med_id]),
        {"min_storage_temp_c": "30.00", "max_storage_temp_c": "10.00"},
        format="json",
    )
    assert bad_temp.status_code == status.HTTP_400_BAD_REQUEST

    # Deactivate action
    deact_res = client.post(reverse("products:medicine-deactivate", args=[med_id]))
    assert deact_res.status_code == status.HTTP_200_OK
    assert deact_res.json()["data"]["is_active"] is False
