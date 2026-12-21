"""Tests for Task 052 supplier registration, compliance approval, and offerings."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.products.models import DosageForm, Manufacturer, Medicine, MedicineCategory

User = get_user_model()


@pytest.mark.django_db
def test_supplier_registration_approval_and_offerings_flow():
    supplier_user = User.objects.create_user(
        email="sup052@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Sup",
        last_name="Portal",
        role=RoleChoices.SUPPLIER,
        is_active=True,
    )
    pharmacist = User.objects.create_user(
        email="pharm052@pharmatrack.test",
        password="StrongPassword123!",
        first_name="Chief",
        last_name="Pharmacist",
        role=RoleChoices.PHARMACIST,
        is_active=True,
    )

    category = MedicineCategory.objects.create(code="SUPCAT052", name="Dermatology")
    manufacturer = Manufacturer.objects.create(code="MFG052", name="DermCare")
    dosage = DosageForm.objects.create(code="CRM052", name="Cream")
    medicine = Medicine.objects.create(
        sku="MED-052-1",
        brand_name="DermaRelief 052",
        generic_name="Hydrocortisone",
        category=category,
        manufacturer=manufacturer,
        dosage_form=dosage,
        strength="1%",
        unit_price="15.00",
        reorder_level=20,
    )

    client = APIClient()
    client.force_authenticate(user=supplier_user)

    reg_resp = client.post(
        "/api/v1/suppliers/",
        {
            "code": "sup-052",
            "name": "Apex Pharma Supply",
            "license_number": "lic-dea-052",
            "email": "compliance@apexpharma.test",
            "payment_terms_days": 30,
            "lead_time_days": 5,
            "is_approved": True,  # ignored on creation because read_only
        },
        format="json",
    )
    assert reg_resp.status_code == status.HTTP_201_CREATED
    assert reg_resp.data["code"] == "SUP-052"
    assert reg_resp.data["is_approved"] is False
    supplier_id = reg_resp.data["id"]

    # Supplier cannot self-approve
    self_approve = client.post(f"/api/v1/suppliers/{supplier_id}/approve/")
    assert self_approve.status_code == status.HTTP_403_FORBIDDEN

    # Pharmacist approves supplier
    client.force_authenticate(user=pharmacist)
    approve_resp = client.post(f"/api/v1/suppliers/{supplier_id}/approve/")
    assert approve_resp.status_code == status.HTTP_200_OK
    assert approve_resp.data["data"]["is_approved"] is True

    # Register medicine offering
    offering = client.post(
        "/api/v1/supplier-offerings/",
        {
            "supplier": supplier_id,
            "medicine": str(medicine.id),
            "unit_cost": "9.75",
            "minimum_order_quantity": 25,
            "lead_time_days": 4,
            "is_preferred": True,
        },
        format="json",
    )
    assert offering.status_code == status.HTTP_201_CREATED
    assert offering.data["supplier_code"] == "SUP-052"
    assert offering.data["medicine_sku"] == "MED-052-1"

    # Suspend supplier
    suspend_resp = client.post(f"/api/v1/suppliers/{supplier_id}/suspend/")
    assert suspend_resp.status_code == status.HTTP_200_OK
    assert suspend_resp.data["data"]["is_active"] is False
